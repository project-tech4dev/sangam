"""Reads and writes on the Graphiti knowledge graph in Neo4j."""

from __future__ import annotations

import asyncio
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from app.core.extract import extract_pdf_text
from app.integrations import graphiti, storage
from app.integrations.graph_ontology import edge_allowed, entity_type, extraction_kwargs
from app.repositories.graph_catalog import link_nodes, reconcile_closed, vocabulary

TEXT_TYPES = (".md", ".txt", ".csv", ".json", ".html", ".htm")
CHUNK_CHARS = 8_000  # Graphiti extracts per episode; a whole report in one prompt loses facts
_in_flight: set[asyncio.Task] = set()  # asyncio holds tasks weakly; a shielded chunk must outlive a stop


async def endpoints(client, uuids: list[str]) -> dict[str, dict]:
    records, _, _ = await client.driver.execute_query(
        "MATCH (n:Entity) WHERE n.uuid IN $uuids RETURN n.uuid AS uuid, n.name AS name, labels(n) AS labels, "
        "n.sangam_id AS sangam_id", uuids=uuids)
    return {r["uuid"]: {"name": r["name"], "type": entity_type(r["labels"]) or "Entity", "sangam_id": r["sangam_id"]}
            for r in records}


async def search(client, *, query: str, group_id: str | None, limit: int, types: list[str] | None = None) -> list[dict]:
    """Facts matching the query; with types, only facts whose two ends are both one of those types."""
    from graphiti_core.search.search_filters import SearchFilters

    edges = await client.search(query=query, num_results=limit, group_ids=[group_id] if group_id else None,
                                search_filter=SearchFilters(node_labels=types) if types else None)
    ends = await endpoints(client, list({u for e in edges for u in (e.source_node_uuid, e.target_node_uuid)}))
    return [{"uuid": e.uuid, "fact": e.fact, "name": e.name, "valid_at": e.valid_at, "invalid_at": e.invalid_at,
             "source": ends.get(e.source_node_uuid), "target": ends.get(e.target_node_uuid)} for e in edges]


async def extract(client, pool, *, name: str, text: str, source_description: str, group_id: str,
                  vocab: dict[str, list[str]], mark: dict | None = None) -> dict:
    """One trace per episode, grouped by document, so Langfuse shows each chunk's and each file's time and cost."""
    inputs = {"episode": name, "group_id": group_id, "chars": len(text), "source": source_description}
    with graphiti.traced("graph_add_episode", inputs=inputs,
                         session_id=(mark or {}).get("sangam_source") or name) as done:
        result = await _extract(client, pool, name=name, text=text, source_description=source_description,
                                group_id=group_id, vocab=vocab, mark=mark)
        done({"entities": len(result["entities"]), "facts": len(result["facts"]),
              "dropped_facts": result["dropped_facts"], "unmapped": result["unmapped"]})
    await graphiti.flush_traces()
    return result


async def _extract(client, pool, *, name: str, text: str, source_description: str, group_id: str,
                   vocab: dict[str, list[str]], mark: dict | None = None) -> dict:
    """add_episode under the ontology, drop facts it does not allow, fold entities into the catalog, then stamp mark."""
    from graphiti_core.edges import EntityEdge
    from graphiti_core.nodes import EpisodeType

    result = await client.add_episode(
        name=name,
        episode_body=text,
        source=EpisodeType.text,
        source_description=source_description,
        reference_time=datetime.now(UTC),
        group_id=group_id,
        **extraction_kwargs(vocab),
    )
    nodes = list({n.uuid: n for n in result.nodes}.values())  # Graphiti repeats a node or edge once per mention
    edges = list({e.uuid: e for e in result.edges}.values())
    labels = {n.uuid: n.labels for n in nodes}
    missing = {u for e in edges for u in (e.source_node_uuid, e.target_node_uuid)} - labels.keys()
    if missing:
        records, _, _ = await client.driver.execute_query(
            "MATCH (n:Entity) WHERE n.uuid IN $uuids RETURN n.uuid AS uuid, labels(n) AS labels", uuids=list(missing))
        labels.update({r["uuid"]: r["labels"] for r in records})
    kept, dropped = [], []
    for e in edges:
        allowed = edge_allowed(e.name, labels.get(e.source_node_uuid, []), labels.get(e.target_node_uuid, []))
        (kept if allowed else dropped).append(e)
    if dropped:
        await EntityEdge.delete_by_uuids(client.driver, [e.uuid for e in dropped])
    linked = await link_nodes(client, pool, nodes)
    unmapped = await reconcile_closed(client, group_id=group_id, nodes=nodes, linked=linked)
    if mark:  # last, so an episode without the mark is one whose clean-up never finished
        await client.driver.execute_query("MATCH (e:Episodic {uuid: $uuid}) SET e += $mark",
                                          uuid=result.episode.uuid, mark=mark)
    return {
        "entities": [{"name": n.name, "type": entity_type(n.labels) or "Entity", "sangam_id": linked.get(n.uuid)}
                     for n in nodes],
        "facts": [e.fact for e in kept],
        "dropped_facts": [f"{e.name}: {e.fact}" for e in dropped],
        "unmapped": unmapped,
    }


async def add_episode(client, pool, *, text: str, name: str, source_description: str, group_id: str) -> dict:
    return await extract(client, pool, name=name, text=text, source_description=source_description,
                         group_id=group_id, vocab=await vocabulary(pool))


async def groups(client) -> list[dict]:
    records, _, _ = await client.driver.execute_query("""
        MATCH (n) WHERE n.group_id IS NOT NULL
        RETURN n.group_id AS group_id, count(n) AS nodes, count(CASE WHEN n:Episodic THEN 1 END) AS episodes
        ORDER BY group_id""")
    return [dict(r) for r in records]


async def clear(client, *, group_id: str | None) -> int:
    from graphiti_core.utils.maintenance.graph_data_operations import clear_data

    where = "WHERE n.group_id = $group_id" if group_id else ""
    records, _, _ = await client.driver.execute_query(
        f"MATCH (n) {where} RETURN count(n) AS n", group_id=group_id)
    await clear_data(client.driver, group_ids=[group_id] if group_id else None)
    return records[0]["n"]


def document_text(key: str, data: bytes) -> str | None:
    """The file's text, or None for a type not read yet (.xlsx, images)."""
    suffix = Path(key).suffix.lower()
    if suffix == ".pdf":
        with tempfile.NamedTemporaryFile(suffix=".pdf") as handle:
            handle.write(data)
            handle.flush()
            text, _ = extract_pdf_text(Path(handle.name), max_chars=None)
        return text
    if suffix in TEXT_TYPES:
        return data.decode("utf-8", errors="replace")
    return None


def chunks(text: str, size: int = CHUNK_CHARS) -> list[str]:
    text = text.strip()
    return [text[i:i + size] for i in range(0, len(text), size)]


def _version(f: dict) -> str:
    return f"{f.get('updated_at')}|{f.get('size')}"


async def _episode_done(client, name: str, group_id: str, version: str) -> bool:
    """True when this chunk of this version of the file went through the whole clean-up."""
    records, _, _ = await client.driver.execute_query(
        "MATCH (e:Episodic {name: $name, group_id: $group_id, sangam_version: $version}) RETURN count(e) AS n",
        name=name, group_id=group_id, version=version)
    return records[0]["n"] > 0


async def _files_done(client, group_id: str, start: str) -> set[tuple[str, str]]:
    """(bucket/key, version) of the files under start that are whole in the graph or lastingly unreadable."""
    records, _, _ = await client.driver.execute_query(
        "MATCH (e:Episodic {group_id: $group_id}) WHERE e.sangam_source STARTS WITH $start "
        "WITH e.sangam_source AS source, e.sangam_version AS version, max(e.sangam_chunks) AS chunks, "
        "count(DISTINCT e.name) AS done WHERE done >= chunks RETURN source, version "
        "UNION MATCH (s:SkippedDocument {group_id: $group_id}) WHERE s.sangam_source STARTS WITH $start "
        "RETURN s.sangam_source AS source, s.sangam_version AS version",
        group_id=group_id, start=start)
    return {(r["source"], r["version"]) for r in records}


async def _skip_document(client, group_id: str, source: str, version: str, reason: str) -> None:
    """Remember a file with no text so later runs pass it over; a new version of it is tried again."""
    await client.driver.execute_query(
        "MERGE (s:SkippedDocument {group_id: $group_id, sangam_source: $source}) "
        "SET s.sangam_version = $version, s.reason = $reason",
        group_id=group_id, source=source, version=version, reason=reason)


async def _remove_episodes(client, where: str, **params) -> None:
    """Delete the matching episodes and the facts only they state; facts others state, or the catalog owns, stay."""
    found, _, _ = await client.driver.execute_query(
        f"MATCH (e:Episodic {{group_id: $group_id}}) WHERE {where} RETURN e.uuid AS uuid, e.entity_edges AS edges",
        **params)
    gone = [r["uuid"] for r in found]
    if not gone:
        return
    edges = list({u for r in found for u in (r["edges"] or [])})
    # One pass over the edges, so a fact stated by several removed episodes is left with none and deleted.
    await client.driver.execute_query(
        "MATCH ()-[r:RELATES_TO]->() WHERE r.uuid IN $edges "
        "SET r.episodes = [x IN r.episodes WHERE NOT x IN $gone] "
        "WITH r WHERE size(r.episodes) = 0 AND NOT coalesce(r.from_catalog, false) DELETE r", edges=edges, gone=gone)
    await client.driver.execute_query("MATCH (e:Episodic) WHERE e.uuid IN $gone DETACH DELETE e", gone=gone)


async def document_events(client, pool, *, bucket: str, key: str, size: int | None, version: str, group_id: str,
                          vocab: dict[str, list[str]]):
    """One Storage file into the graph, a chunk per episode, yielding a progress event at each step."""
    result = {"key": key, "status": "added", "chunks": 0, "entities": 0, "facts": 0, "dropped_facts": 0,
              "reason": None, "parts": []}
    yield {"event": "downloading", "key": key, "bytes": size}
    data = await storage.download(bucket, key)
    if data is None:
        yield {"event": "file_done", "file": {**result, "status": "failed", "reason": "could not download"}}
        return
    yield {"event": "extracting", "key": key, "bytes": len(data), "type": Path(key).suffix.lower() or None}
    text = await asyncio.to_thread(document_text, key, data)
    if text is None:
        reason = f"{Path(key).suffix or 'no extension'} is not read yet"
        yield {"event": "file_done", "file": {**result, "status": "skipped", "reason": reason}}
        return
    parts = chunks(text)
    yield {"event": "chunked", "key": key, "chars": len(text.strip()), "chunks": len(parts), "chunk_chars": CHUNK_CHARS}
    source = f"{bucket}/{key}"
    if not parts:
        await _skip_document(client, group_id, source, version, "no text layer")
        yield {"event": "file_done", "file": {**result, "status": "skipped", "reason": "no text layer (likely scanned)"}}
        return
    # A rewritten file replaces what the old text gave the graph.
    await _remove_episodes(client, "e.sangam_source = $source AND e.sangam_version <> $version",
                           group_id=group_id, source=source, version=version)
    for index, part in enumerate(parts, start=1):
        name = f"{source}#{index}"
        if await _episode_done(client, name, group_id, version):
            chunk = {"index": index, "chars": len(part), "status": "skipped", "entities": [], "facts": [],
                     "dropped_facts": [], "unmapped": []}
            result["parts"].append(chunk)
            yield {"event": "chunk_done", "key": key, "total": len(parts), "episode": name, "chunk": chunk}
            continue
        yield {"event": "chunk_start", "key": key, "index": index, "total": len(parts), "chars": len(part),
               "episode": name, "group_id": group_id, "preview": part[:200]}
        # An episode with no mark is a chunk whose clean-up failed: redo it whole.
        await _remove_episodes(client, "e.name = $name AND e.sangam_version IS NULL", group_id=group_id, name=name)
        # Stopping cancels this generator; a chunk Graphiti has started still lands whole, never half-written.
        task = asyncio.ensure_future(extract(
            client, pool, name=name, text=part, group_id=group_id, vocab=vocab,
            source_description=f"supabase storage {bucket}/{key} (part {index} of {len(parts)})",
            mark={"sangam_source": source, "sangam_version": version, "sangam_chunks": len(parts)},
        ))
        _in_flight.add(task)
        task.add_done_callback(_in_flight.discard)
        extracted = await asyncio.shield(task)
        chunk = {"index": index, "chars": len(part), "status": "added", **extracted}
        result["chunks"] += 1
        result["entities"] += len(chunk["entities"])
        result["facts"] += len(chunk["facts"])
        result["dropped_facts"] += len(chunk["dropped_facts"])
        result["parts"].append(chunk)
        yield {"event": "chunk_done", "key": key, "total": len(parts), "episode": name, "chunk": chunk}
    if result["chunks"] == 0:
        result = {**result, "status": "skipped", "reason": "already in the graph"}
    yield {"event": "file_done", "file": result}


async def documents_events(client, pool, *, bucket: str, prefix: str, limit: int, group_id: str):
    yield {"event": "listing", "bucket": bucket, "prefix": prefix}
    files = [f for f in await storage.list_all(bucket, prefix) if not f["key"].startswith(storage.TRASH)]
    done = await _files_done(client, group_id, f"{bucket}/{prefix.strip('/')}")
    readable = [f for f in files if Path(f["key"]).suffix.lower() in (".pdf", *TEXT_TYPES)]
    todo = [f for f in readable if (f"{bucket}/{f['key']}", _version(f)) not in done]
    picked = todo[:limit]  # files already whole or unreadable are passed over, so each run moves on to new ones
    vocab = await vocabulary(pool)
    yield {"event": "listed", "bucket": bucket, "prefix": prefix, "group_id": group_id, "found": len(files),
           "in_graph": len(readable) - len(todo),
           "unread": len(files) - len(readable), "reading": [f["key"] for f in picked]}
    for number, f in enumerate(picked, start=1):
        yield {"event": "file_start", "key": f["key"], "number": number, "total": len(picked)}
        try:
            async for event in document_events(client, pool, bucket=bucket, key=f["key"], size=f.get("size"),
                                               version=_version(f), group_id=group_id, vocab=vocab):
                yield event
        except Exception as exc:  # noqa: BLE001 - one bad file must not lose the rest of the batch
            yield {"event": "file_done", "file": {"key": f["key"], "status": "failed", "chunks": 0, "entities": 0,
                                                  "facts": 0, "dropped_facts": 0,
                                                  "reason": f"{type(exc).__name__}: {exc}", "parts": []}}
    yield {"event": "done"}


async def add_documents(client, pool, *, bucket: str, prefix: str, limit: int, group_id: str) -> dict:
    found, results = 0, []
    async for event in documents_events(client, pool, bucket=bucket, prefix=prefix, limit=limit, group_id=group_id):
        if event["event"] == "listed":
            found = event["found"]
        elif event["event"] == "file_done":
            results.append(event["file"])
    return {"bucket": bucket, "prefix": prefix, "group_id": group_id, "found": found, "files": results}
