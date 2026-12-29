"""The /graph routes, the Graphiti repositories behind them, and the catalog sync, with no Neo4j or Storage."""

import json
import os
from contextlib import asynccontextmanager, contextmanager
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

_env = dict(os.environ)
import graphiti_core.edges as g_edges
import graphiti_core.nodes as g_nodes
from graphiti_core.utils.maintenance import graph_data_operations

os.environ.clear()  # graphiti_core's load_dotenv() must not leak the repo's .env into later tests
os.environ.update(_env)

from app.api.routes import graph_search as routes
from app.core.config import Settings
from app.core.security import ANONYMOUS, get_principal
from app.integrations import graphiti
from app.repositories import graph_catalog, graph_search

THEN = datetime(2024, 1, 1, tzinfo=UTC)
STORAGE_ON = Settings(supabase_url="http://s", supabase_service_key="k")
STORAGE_OFF = Settings(supabase_url="", supabase_service_key="")


class Driver:
    def __init__(self, *answers):
        self.answers, self.queries = list(answers), []

    async def execute_query(self, query, **params):
        self.queries.append((query, params))
        return (self.answers.pop(0) if self.answers else []), None, None


@pytest.fixture
def graph(monkeypatch):
    client = SimpleNamespace(driver=Driver())
    monkeypatch.setattr(graphiti, "client", client)
    return client


@pytest.fixture
def app_client(client_for):
    return client_for(routes.router)


async def test_status_reports_whether_the_graph_is_on(monkeypatch, app_client):
    monkeypatch.setattr(routes, "get_settings", lambda: Settings(neo4j_uri="", openai_api_key=""))
    monkeypatch.setattr(graphiti, "client", None)
    async with app_client as c:
        body = (await c.get("/api/graph/status")).json()
    assert body == {"enabled": False, "reason": "NEO4J_URI is not set"}


async def test_status_says_when_a_configured_graph_failed_to_start(monkeypatch, app_client):
    monkeypatch.setattr(routes, "get_settings", lambda: Settings(neo4j_uri="bolt://n", openai_api_key="k"))
    monkeypatch.setattr(graphiti, "client", None)
    async with app_client as c:
        body = (await c.get("/api/graph/status")).json()
    assert body == {"enabled": False, "reason": "the graph failed to start"}


async def test_status_is_ok_with_a_client(monkeypatch, app_client, graph):
    monkeypatch.setattr(routes, "get_settings", lambda: Settings(neo4j_uri="bolt://n", openai_api_key="k"))
    async with app_client as c:
        assert (await c.get("/api/graph/status")).json() == {"enabled": True, "reason": "ok"}


async def test_routes_need_the_graph(monkeypatch, app_client):
    monkeypatch.setattr(routes, "get_settings", lambda: Settings(neo4j_uri="", openai_api_key=""))
    monkeypatch.setattr(graphiti, "client", None)
    async with app_client as c:
        r = await c.post("/api/graph/search", json={"query": "x"})
    assert r.status_code == 503 and "NEO4J_URI is not set" in r.json()["detail"]


async def test_graph_client_names_a_failed_start(monkeypatch):
    monkeypatch.setattr(routes, "get_settings", lambda: Settings(neo4j_uri="bolt://n", openai_api_key="k"))
    monkeypatch.setattr(graphiti, "client", None)
    with pytest.raises(routes.HTTPException) as exc:
        routes.graph_client()
    assert "failed to start" in exc.value.detail


async def test_search_passes_the_filters_to_the_repository(monkeypatch, app_client, graph):
    seen = {}

    async def search(client, **kwargs):
        seen.update(kwargs)
        return [{"uuid": "u", "fact": "A funds B", "name": "FUNDS"}]

    monkeypatch.setattr(graph_search, "search", search)
    async with app_client as c:
        r = await c.post("/api/graph/search", json={"query": "kabil", "group_id": "g1", "limit": 3,
                                                    "types": ["Funder"]})
    assert r.json()["facts"][0]["fact"] == "A funds B"
    assert seen == {"query": "kabil", "group_id": "g1", "limit": 3, "types": ["Funder"]}


async def test_episode_runs_extraction(monkeypatch, app_client, graph):
    async def add_episode(client, pool, **kwargs):
        assert kwargs["text"] == "hello" and kwargs["group_id"] == "sangam"
        return {"entities": [{"name": "A", "type": "Funder", "sangam_id": None}], "facts": ["f"],
                "dropped_facts": [], "unmapped": []}

    monkeypatch.setattr(graph_search, "add_episode", add_episode)
    async with app_client as c:
        r = await c.post("/api/graph/episodes", json={"text": "hello"})
    assert r.status_code == 200 and r.json()["facts"] == ["f"]


async def test_documents_need_storage(monkeypatch, app_client, graph):
    monkeypatch.setattr(routes, "get_settings", lambda: STORAGE_OFF)
    async with app_client as c:
        assert (await c.post("/api/graph/documents", json={})).status_code == 503
        assert (await c.post("/api/graph/documents/stream", json={})).status_code == 503


async def test_documents_only_read_the_import_archive(monkeypatch, app_client, graph):
    monkeypatch.setattr(routes, "get_settings", lambda: STORAGE_ON)
    async with app_client as c:
        for bucket in ("org-vault", "staff-sources"):
            r = await c.post("/api/graph/documents", json={"bucket": bucket})
            assert r.status_code == 422


async def test_documents_returns_the_batch(monkeypatch, app_client, graph):
    monkeypatch.setattr(routes, "get_settings", lambda: STORAGE_ON)
    seen = {}

    async def add_documents(client, pool, **kwargs):
        seen.update(kwargs)
        return {"bucket": kwargs["bucket"], "prefix": kwargs["prefix"], "group_id": kwargs["group_id"],
                "found": 1, "files": []}

    monkeypatch.setattr(graph_search, "add_documents", add_documents)
    async with app_client as c:
        r = await c.post("/api/graph/documents", json={"prefix": "2025/", "limit": 2})
    assert r.json()["found"] == 1
    assert seen == {"bucket": "source-archive", "prefix": "2025/", "limit": 2, "group_id": "sangam"}


async def test_stream_writes_one_json_event_per_line(monkeypatch, app_client, graph):
    monkeypatch.setattr(routes, "get_settings", lambda: STORAGE_ON)

    async def events(client, pool, **kwargs):
        yield {"event": "listing"}
        yield {"event": "done"}

    monkeypatch.setattr(graph_search, "documents_events", events)
    async with app_client as c:
        r = await c.post("/api/graph/documents/stream", json={})
    assert r.headers["content-type"].startswith("application/x-ndjson")
    assert [json.loads(line)["event"] for line in r.text.splitlines()] == ["listing", "done"]


async def test_catalog_groups_and_clear(monkeypatch, app_client, graph):
    summary = {"group_id": "sangam", "nodes": 2, "edges": 1, "added_nodes": 2, "added_edges": 1,
               "removed_nodes": 0, "removed_edges": 0, "by_type": {"Funder": 2}}

    async def sync(client, pool, group_id):
        return summary

    async def groups(client):
        return [{"group_id": "sangam", "nodes": 3, "episodes": 1}]

    async def clear(client, group_id):
        return 7

    monkeypatch.setattr(graph_catalog, "sync_catalog", sync)
    monkeypatch.setattr(graph_search, "groups", groups)
    monkeypatch.setattr(graph_search, "clear", clear)
    async with app_client as c:
        assert (await c.post("/api/graph/catalog", json={})).json() == summary
        assert (await c.get("/api/graph/groups")).json() == [{"group_id": "sangam", "nodes": 3, "episodes": 1}]
        assert (await c.delete("/api/graph", params={"group_id": "sangam"})).json() == {
            "group_id": "sangam", "nodes_deleted": 7}
        assert (await c.delete("/api/graph", params={"group_id": "bad id"})).status_code == 422


async def test_writes_are_staff_only(client_for, graph):
    app = client_for(routes.router)
    app_client = app
    app_client._transport.app.dependency_overrides[get_principal] = lambda: ANONYMOUS
    async with app_client as c:
        assert (await c.get("/api/graph/groups")).status_code == 401


# --- repositories/graph_search.py ---


async def test_endpoints_names_each_end_with_its_type():
    driver = Driver([{"uuid": "a", "name": "Tata", "labels": ["Entity", "Funder"], "sangam_id": "funder:1"},
                     {"uuid": "b", "name": "Thing", "labels": ["Entity"], "sangam_id": None}])
    found = await graph_search.endpoints(SimpleNamespace(driver=driver), ["a", "b"])
    assert found == {"a": {"name": "Tata", "type": "Funder", "sangam_id": "funder:1"},
                     "b": {"name": "Thing", "type": "Entity", "sangam_id": None}}


async def test_search_filters_by_group_and_type():
    seen = {}

    async def search(**kwargs):
        seen.update(kwargs)
        return [SimpleNamespace(uuid="e", fact="f", name="FUNDS", valid_at=None, invalid_at=None,
                                source_node_uuid="a", target_node_uuid="b")]

    driver = Driver([{"uuid": "a", "name": "Tata", "labels": ["Entity", "Funder"], "sangam_id": None}])
    client = SimpleNamespace(search=search, driver=driver)
    facts = await graph_search.search(client, query="q", group_id="g", limit=4, types=["Funder"])
    assert seen["group_ids"] == ["g"] and seen["num_results"] == 4
    assert seen["search_filter"].node_labels == ["Funder"]
    assert facts[0]["source"]["name"] == "Tata" and facts[0]["target"] is None

    await graph_search.search(client, query="q", group_id=None, limit=1)
    assert seen["group_ids"] is None and seen["search_filter"] is None


async def test_add_episode_extracts_under_the_catalog_vocabulary(monkeypatch):
    async def vocabulary(pool):
        return {"Theme": ["Education"]}

    async def extract(client, pool, **kwargs):
        return kwargs

    monkeypatch.setattr(graph_search, "vocabulary", vocabulary)
    monkeypatch.setattr(graph_search, "extract", extract)
    out = await graph_search.add_episode(None, None, text="t", name="n", source_description="d", group_id="g")
    assert out["vocab"] == {"Theme": ["Education"]} and out["group_id"] == "g"


async def test_extract_looks_up_the_ends_of_facts_the_episode_did_not_return(monkeypatch):
    edge = SimpleNamespace(uuid="e", name="FUNDS", fact="f", source_node_uuid="f", target_node_uuid="far")
    node = SimpleNamespace(uuid="f", name="Tata", labels=["Entity", "Funder"], attributes={})

    async def add_episode(**kwargs):
        return SimpleNamespace(nodes=[node], edges=[edge])

    async def none(*args, **kwargs):
        return {}

    async def no_unmapped(*args, **kwargs):
        return []

    monkeypatch.setattr(graph_search, "link_nodes", none)
    monkeypatch.setattr(graph_search, "reconcile_closed", no_unmapped)
    driver = Driver([{"uuid": "far", "labels": ["Entity", "Organization"]}])
    client = SimpleNamespace(add_episode=add_episode, driver=driver)
    out = await graph_search.extract(client, None, name="n", text="t", source_description="d", group_id="g",
                                     vocab={})
    assert out["facts"] == ["f"] and out["dropped_facts"] == []
    assert "n.uuid IN $uuids" in driver.queries[0][0]


async def test_groups_lists_counts():
    driver = Driver([{"group_id": "sangam", "nodes": 3, "episodes": 1}])
    assert await graph_search.groups(SimpleNamespace(driver=driver)) == [
        {"group_id": "sangam", "nodes": 3, "episodes": 1}]


@pytest.mark.parametrize("group_id", ["sangam", None])
async def test_clear_counts_then_deletes(monkeypatch, group_id):
    cleared = {}

    async def clear_data(driver, group_ids=None):
        cleared["ids"] = group_ids

    monkeypatch.setattr(graph_data_operations, "clear_data", clear_data)
    driver = Driver([{"n": 5}])
    assert await graph_search.clear(SimpleNamespace(driver=driver), group_id=group_id) == 5
    assert cleared["ids"] == ([group_id] if group_id else None)
    assert ("WHERE n.group_id" in driver.queries[0][0]) == bool(group_id)


def test_document_text_reads_text_pdf_and_skips_the_rest(monkeypatch):
    assert graph_search.document_text("a.MD", "héllo".encode()) == "héllo"
    assert graph_search.document_text("a.xlsx", b"x") is None
    assert graph_search.document_text("noext", b"x") is None
    seen = {}

    def extract_pdf_text(path, max_chars):
        seen["max_chars"] = max_chars
        return "pdf words", 3

    monkeypatch.setattr(graph_search, "extract_pdf_text", extract_pdf_text)
    assert graph_search.document_text("r.pdf", b"%PDF") == "pdf words"
    assert seen["max_chars"] is None


def test_chunks_split_on_size():
    assert graph_search.chunks("  abcdefg  ", 3) == ["abc", "def", "g"]
    assert graph_search.chunks("   ") == []


def _extracted(**over):
    return {"entities": [{"name": "A", "type": "Funder", "sangam_id": None}], "facts": ["f"],
            "dropped_facts": [], "unmapped": [], **over}


async def _no_removal(client, where, **params):
    return None


async def _events(**kwargs):
    return [e async for e in graph_search.document_events(
        SimpleNamespace(), None, bucket="source-archive", size=10, version="v1", group_id="g", vocab={}, **kwargs)]


async def test_a_file_that_cannot_be_downloaded_fails(monkeypatch):
    async def download(bucket, key):
        return None

    monkeypatch.setattr(graph_search.storage, "download", download)
    events = await _events(key="a.md")
    assert events[-1]["file"]["status"] == "failed" and events[-1]["file"]["reason"] == "could not download"


async def test_an_unread_type_is_skipped_with_its_extension(monkeypatch):
    async def download(bucket, key):
        return b"x"

    monkeypatch.setattr(graph_search.storage, "download", download)
    events = await _events(key="a.xlsx")
    assert events[-1]["file"]["status"] == "skipped" and ".xlsx" in events[-1]["file"]["reason"]


async def test_an_empty_text_layer_is_skipped(monkeypatch):
    async def download(bucket, key):
        return b"   "

    skipped = []

    async def skip(client, group_id, source, version, reason):
        skipped.append((source, version, reason))

    monkeypatch.setattr(graph_search.storage, "download", download)
    monkeypatch.setattr(graph_search, "_skip_document", skip)
    events = await _events(key="a.txt")
    assert events[-1]["file"]["reason"] == "no text layer (likely scanned)"
    assert skipped == [("source-archive/a.txt", "v1", "no text layer")]


async def test_each_chunk_is_one_episode_and_known_ones_are_skipped(monkeypatch):
    async def download(bucket, key):
        return b"a" * (graph_search.CHUNK_CHARS + 1)

    async def extract(client, pool, **kwargs):
        return _extracted()

    present = {"source-archive/a.txt#1"}

    async def done(client, name, group_id, version):
        return name in present

    monkeypatch.setattr(graph_search.storage, "download", download)
    monkeypatch.setattr(graph_search, "extract", extract)
    monkeypatch.setattr(graph_search, "_episode_done", done)
    monkeypatch.setattr(graph_search, "_remove_episodes", _no_removal)
    events = await _events(key="a.txt")
    kinds = [e["event"] for e in events]
    assert kinds == ["downloading", "extracting", "chunked", "chunk_done", "chunk_start", "chunk_done", "file_done"]
    done = events[-1]["file"]
    assert done["status"] == "added" and done["chunks"] == 1 and done["entities"] == 1 and done["facts"] == 1
    assert [p["status"] for p in done["parts"]] == ["skipped", "added"]


async def test_a_file_already_in_the_graph_is_skipped(monkeypatch):
    async def download(bucket, key):
        return b"abc"

    async def done(client, name, group_id, version):
        return True

    monkeypatch.setattr(graph_search.storage, "download", download)
    monkeypatch.setattr(graph_search, "_episode_done", done)
    monkeypatch.setattr(graph_search, "_remove_episodes", _no_removal)
    events = await _events(key="a.txt")
    assert events[-1]["file"]["reason"] == "already in the graph"


async def test_episode_done_counts_by_name_group_and_version():
    driver = Driver([{"n": 1}], [{"n": 0}])
    client = SimpleNamespace(driver=driver)
    assert await graph_search._episode_done(client, "x", "g", "v1") is True
    assert await graph_search._episode_done(client, "x", "g", "v1") is False
    assert "sangam_version: $version" in driver.queries[0][0]


async def test_a_chunk_is_marked_only_after_its_clean_up(monkeypatch):
    order = []

    async def add_episode(**kwargs):
        return SimpleNamespace(nodes=[], edges=[], episode=SimpleNamespace(uuid="ep"))

    async def none(*args, **kwargs):
        order.append("cleanup")
        return {}

    async def no_unmapped(*args, **kwargs):
        order.append("reconcile")
        return []

    class Marking(Driver):
        async def execute_query(self, query, **params):
            order.append(("mark", params["uuid"], params["mark"]))
            return await super().execute_query(query, **params)

    monkeypatch.setattr(graph_search, "link_nodes", none)
    monkeypatch.setattr(graph_search, "reconcile_closed", no_unmapped)
    client = SimpleNamespace(add_episode=add_episode, driver=Marking([]))
    await graph_search.extract(client, None, name="n", text="t", source_description="d", group_id="g", vocab={},
                               mark={"sangam_version": "v1"})
    assert order == ["cleanup", "reconcile", ("mark", "ep", {"sangam_version": "v1"})]


async def test_a_chunk_without_a_mark_is_removed_and_redone(monkeypatch):
    async def download(bucket, key):
        return b"abc"

    async def extract(client, pool, **kwargs):
        removed.append("extract")
        assert kwargs["mark"] == {"sangam_source": "source-archive/a.txt", "sangam_version": "v1",
                                  "sangam_chunks": 1}
        return _extracted()

    async def done(client, name, group_id, version):
        return False

    removed = []

    async def remove(client, where, **params):
        removed.append((where, params))

    monkeypatch.setattr(graph_search.storage, "download", download)
    monkeypatch.setattr(graph_search, "extract", extract)
    monkeypatch.setattr(graph_search, "_episode_done", done)
    monkeypatch.setattr(graph_search, "_remove_episodes", remove)
    events = await _events(key="a.txt")
    assert events[-1]["file"]["status"] == "added"
    stale, unfinished, _ = removed
    assert "sangam_version <> $version" in stale[0] and stale[1]["source"] == "source-archive/a.txt"
    assert "sangam_version IS NULL" in unfinished[0] and unfinished[1]["name"] == "source-archive/a.txt#1"
    assert removed[-1] == "extract"


async def test_files_done_reads_whole_files_by_source_and_version():
    driver = Driver([{"source": "b/a.md", "version": "v1"}])
    done = await graph_search._files_done(SimpleNamespace(driver=driver), "g", "b/")
    assert done == {("b/a.md", "v1")} and "done >= chunks" in driver.queries[0][0]
    assert "SkippedDocument" in driver.queries[0][0]


async def test_skip_document_remembers_the_version_without_text():
    driver = Driver([])
    await graph_search._skip_document(SimpleNamespace(driver=driver), "g", "b/a.pdf", "v1", "no text layer")
    query, params = driver.queries[0]
    assert "MERGE (s:SkippedDocument" in query and params["version"] == "v1" and params["source"] == "b/a.pdf"


async def test_remove_episodes_keeps_catalog_facts_and_deletes_the_ones_left_with_no_source():
    driver = Driver([{"uuid": "a", "edges": ["f1"]}, {"uuid": "b", "edges": ["f1", "f2"]}])
    await graph_search._remove_episodes(SimpleNamespace(driver=driver), "e.name = $name", group_id="g", name="n")
    find, strip, delete = driver.queries
    assert "e.name = $name" in find[0]
    assert set(strip[1]["edges"]) == {"f1", "f2"} and strip[1]["gone"] == ["a", "b"]
    assert "NOT x IN $gone" in strip[0] and "size(r.episodes) = 0 AND NOT coalesce(r.from_catalog, false)" in strip[0]
    assert "DETACH DELETE e" in delete[0] and delete[1] == {"gone": ["a", "b"]}


async def test_remove_episodes_with_no_match_writes_nothing():
    driver = Driver([])
    await graph_search._remove_episodes(SimpleNamespace(driver=driver), "e.name = $name", group_id="g", name="n")
    assert len(driver.queries) == 1


async def test_one_bad_file_does_not_stop_the_batch(monkeypatch):
    async def listing(bucket, prefix):
        return [{"key": "bad.md", "size": 1}, {"key": "ok.md"}]

    async def whole(client, group_id, start):
        return set()

    async def vocab(pool):
        return {}

    async def document_events(client, pool, *, key, **kwargs):
        if key == "bad.md":
            raise RuntimeError("boom")
        yield {"event": "file_done", "file": {"key": key, "status": "added"}}

    monkeypatch.setattr(graph_search.storage, "list_all", listing)
    monkeypatch.setattr(graph_search, "vocabulary", vocab)
    monkeypatch.setattr(graph_search, "document_events", document_events)
    monkeypatch.setattr(graph_search, "_files_done", whole)
    out = await graph_search.add_documents(None, None, bucket="source-archive", prefix="", limit=5, group_id="g")
    assert out["found"] == 2
    assert [(f["key"], f["status"]) for f in out["files"]] == [("bad.md", "failed"), ("ok.md", "added")]
    assert out["files"][0]["reason"] == "RuntimeError: boom"


# --- repositories/graph_catalog.py ---


class Conn:
    """Answers each query with the rows of the first `answers` key its SQL contains."""

    def __init__(self, answers):
        self.answers, self.sql = answers, []

    async def execute(self, sql, params=None):
        self.sql.append((sql, params))
        rows = next((rows for key, rows in self.answers.items() if key in sql), [])

        async def fetchall():
            return rows
        return SimpleNamespace(fetchall=fetchall)


class Pool:
    def __init__(self, answers):
        self.conn = Conn(answers)

    @asynccontextmanager
    async def connection(self):
        yield self.conn


async def test_vocabulary_falls_back_when_a_taxonomy_is_not_seeded():
    pool = Pool({})
    assert await graph_catalog.vocabulary(pool) == {"Theme": [], "Scheme": [], "PopulationGroup": []}
    assert sum("FROM tags" in sql for sql, _ in pool.conn.sql) == 4  # Theme tried its fallback kind too

    seeded = Pool({"FROM tags": [{"label": "Education"}]})
    assert (await graph_catalog.vocabulary(seeded))["Theme"] == ["Education"]


async def test_read_catalog_only_lists_public_partner_lines():
    pool = Pool({"WITH RECURSIVE": [{"id": 4}]})
    rows = await graph_catalog.read_catalog(pool)
    assert set(rows) >= {"orgs", "funders", "locations", "programs", "tags", "partner_lines"}
    partner = next(sql for sql, _ in pool.conn.sql if "kind = 'partner'" in sql)
    assert "AND is_public" in partner
    places = next(p for sql, p in pool.conn.sql if "FROM locations WHERE id = ANY" in sql)
    assert places == ([4],)


async def test_read_catalog_leaves_out_hidden_orgs_funders_and_what_hangs_off_them():
    pool = Pool({})
    await graph_catalog.read_catalog(pool)
    for sql, _ in pool.conn.sql:
        if any(t in sql for t in ("FROM orgs", "FROM funders", "FROM org_", "FROM funder_", "FROM program")):
            assert "registry_status <> 'hidden'" in sql, sql
    partner = next(sql for sql, _ in pool.conn.sql if "kind = 'partner'" in sql)
    assert partner.count("registry_status <> 'hidden'") == 2  # the funder and the partner org


async def test_read_catalog_does_not_read_a_stated_funder_tag_as_focus():
    pool = Pool({})
    await graph_catalog.read_catalog(pool)
    sql = next(q for q, _ in pool.conn.sql if "SELECT funder_id, tag_id FROM funder_tags" in q)
    assert "role <> 'stated'" in sql


async def test_a_name_never_links_to_a_hidden_org_or_funder():
    sql = []

    class Spy:
        async def execute(self, query, params=None):
            sql.append(query)

            async def fetchall():
                return []
            return SimpleNamespace(fetchall=fetchall)

    await graph_catalog.find_sangam_id(Spy(), "Organization", "Secret Trust")
    assert sql and all("registry_status <> 'hidden'" in q for q in sql)


@pytest.mark.parametrize("label,rows,expected", [
    ("Organization", [[{"id": 3}]], "org:3"),
    ("Organization", [[], [{"id": 8}]], "funder:8"),
    ("Funder", [[{"id": 2}]], "funder:2"),
    ("Location", [[], [{"id": 5}]], "location:5"),
    ("Theme", [[{"id": 9}]], "tag:9"),
    ("Unknown", [], None),
])
async def test_find_sangam_id_tries_each_table_in_order(label, rows, expected):
    answers = list(rows)

    class Seq:
        async def execute(self, sql, params=None):
            hit = answers.pop(0) if answers else []

            async def fetchall():
                return hit
            return SimpleNamespace(fetchall=fetchall)

    assert await graph_catalog.find_sangam_id(Seq(), label, "Some name") == expected


async def test_link_nodes_keeps_existing_ids_and_writes_the_new_ones():
    kept = SimpleNamespace(uuid="k", name="K", labels=["Entity", "Funder"], attributes={"sangam_id": "funder:1"})
    new = SimpleNamespace(uuid="n", name="Pratham", labels=["Entity", "Organization"], attributes={})
    plain = SimpleNamespace(uuid="p", name="Thing", labels=["Entity"], attributes={})
    pool = Pool({"FROM orgs": [{"id": 6}]})
    driver = Driver()
    linked = await graph_catalog.link_nodes(SimpleNamespace(driver=driver), pool, [kept, new, plain])
    assert linked == {"k": "funder:1", "n": "org:6"}
    assert new.attributes["sangam_id"] == "org:6"
    assert driver.queries[0][1]["rows"] == [{"uuid": "k", "sangam_id": "funder:1"},
                                            {"uuid": "n", "sangam_id": "org:6"}]


async def test_link_nodes_writes_nothing_when_nothing_links():
    plain = SimpleNamespace(uuid="p", name="Thing", labels=["Entity"], attributes={})
    driver = Driver()
    assert await graph_catalog.link_nodes(SimpleNamespace(driver=driver), Pool({}), [plain]) == {}
    assert driver.queries == []


def _rows():
    return {
        "orgs": [{"id": 1, "name": "Pratham", "legal_form": "trust"}],
        "funders": [{"id": 2, "name": "Tata Trusts", "funder_type": "foundation"}],
        "locations": [{"id": 3, "name": "Assam", "kind": "state", "parent_id": None}],
        "programs": [], "tags": [], "org_locations": [], "funder_locations": [], "org_tags": [],
        "funder_tags": [], "program_tags": [],
        "partner_lines": [{"id": 10, "funder_id": 2, "partner_org_id": 1, "amount": 5, "fiscal_year": "2024",
                           "project_name": None}],
    }


@pytest.mark.parametrize("existing", [False, True])
async def test_sync_catalog_writes_nodes_and_edges_with_fixed_ids(monkeypatch, existing):
    saved, embedded = {"nodes": [], "edges": []}, []

    async def read(pool):
        return _rows()

    node_ids = {graph_catalog.node_uuid("g", s) for s in ("org:1", "funder:2", "location:3")}
    old_node = lambda u: SimpleNamespace(uuid=u, summary="from a document", attributes={"kept": 1},
                                         name="Pratham", name_embedding=[0.1])
    edge_key = graph_catalog.edge_uuid("g", {"name": "FUNDS", "source": "funder:2", "target": "org:1",
                                             "attributes": {"activity_id": 10}})

    async def get_nodes(driver, uuids):
        return [old_node(u) for u in uuids if u in node_ids][:1] if existing else []

    async def get_edges(driver, uuids):
        old = SimpleNamespace(uuid=edge_key, created_at=THEN, valid_at=None, episodes=["ep"], fact="x",
                              fact_embedding=[0.2])
        return [old] if existing else []

    async def save_node(self, driver):
        saved["nodes"].append(self)

    async def save_edge(self, driver):
        saved["edges"].append(self)

    async def embed_nodes(embedder, nodes):
        embedded.extend(nodes)

    async def embed_edges(embedder, edges):
        embedded.extend(edges)

    monkeypatch.setattr(graph_catalog, "read_catalog", read)
    monkeypatch.setattr(g_nodes.EntityNode, "get_by_uuids", staticmethod(get_nodes))
    monkeypatch.setattr(g_edges.EntityEdge, "get_by_uuids", staticmethod(get_edges))
    monkeypatch.setattr(g_nodes.EntityNode, "save", save_node)
    monkeypatch.setattr(g_edges.EntityEdge, "save", save_edge)
    monkeypatch.setattr(g_nodes, "create_entity_node_embeddings", embed_nodes)
    monkeypatch.setattr(g_edges, "create_entity_edge_embeddings", embed_edges)
    driver = Driver([{"edges": 1, "nodes": 2}])
    client = SimpleNamespace(driver=driver, embedder=None)

    out = await graph_catalog.sync_catalog(client, None, group_id="g")

    assert out["nodes"] == 3 and out["edges"] == 1
    assert out["by_type"] == {"Organization": 1, "Funder": 1, "Location": 1}
    assert out["removed_nodes"] == 2 and out["removed_edges"] == 1
    assert {n.uuid for n in saved["nodes"]} == node_ids
    assert [e.uuid for e in saved["edges"]] == [edge_key]
    assert all(n.attributes["from_catalog"] for n in saved["nodes"])
    assert driver.queries[0][1]["edges"] == [edge_key]
    if existing:
        assert out["added_nodes"] == 2 and out["added_edges"] == 0
        assert any(n.summary == "from a document" for n in saved["nodes"])
        assert saved["edges"][0].created_at == THEN and saved["edges"][0].episodes == ["ep"]
    else:
        assert out["added_nodes"] == 3 and out["added_edges"] == 1
        assert len(embedded) == 4  # every new node and edge needs its embedding


# --- integrations/graphiti.py ---


async def test_open_graph_gives_up_cleanly_when_neo4j_is_unreachable(monkeypatch):
    async def home(settings):
        raise OSError("no route")

    monkeypatch.setattr(graphiti, "_home_database", home)
    monkeypatch.setattr(graphiti, "client", None)
    settings = Settings(neo4j_uri="bolt://n", neo4j_user="u", neo4j_password="p", openai_api_key="k")
    assert await graphiti.open_graph(settings) is None
    assert graphiti.client is None


async def test_open_graph_closes_a_client_whose_indices_failed(monkeypatch):
    import graphiti_core
    from graphiti_core.driver import neo4j_driver

    closed = []

    class Broken:
        def __init__(self, graph_driver, llm_client):
            pass

        async def build_indices_and_constraints(self):
            raise RuntimeError("down")

        async def close(self):
            closed.append(True)

    async def home(settings):
        return "db"

    monkeypatch.setattr(graphiti_core, "Graphiti", Broken)
    monkeypatch.setattr(neo4j_driver, "Neo4jDriver", lambda *a, **k: "driver")
    monkeypatch.setattr(graphiti, "_home_database", home)
    monkeypatch.setattr(graphiti, "client", None)
    settings = Settings(neo4j_uri="bolt://n", neo4j_user="u", neo4j_password="p", openai_api_key="k")
    assert await graphiti.open_graph(settings) is None
    assert closed == [True]


async def test_home_database_asks_the_server(monkeypatch):
    import neo4j

    class FakeDriver:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

        async def execute_query(self, query, database_=None):
            return [{"name": "instance-db"}], None, None

    monkeypatch.setattr(neo4j.AsyncGraphDatabase, "driver", lambda uri, auth: FakeDriver())
    settings = Settings(neo4j_uri="bolt://n", neo4j_user="u", neo4j_password="p")
    assert await graphiti._home_database(settings) == "instance-db"


def test_traced_is_a_no_op_without_langfuse():
    with graphiti.traced("graph_add_episode", inputs={"episode": "n"}, session_id="s") as done:
        done({"facts": 1})
    assert graphiti._openai(Settings(openai_api_key="k")) is None


def test_the_graph_gets_langfuses_openai_client_when_tracing_is_set(monkeypatch):
    import langfuse.openai as lf_openai

    class Stub:
        def __init__(self, api_key):
            self.api_key = api_key

    monkeypatch.setattr(lf_openai, "AsyncOpenAI", Stub)
    monkeypatch.setattr(graphiti, "ensure_tracing", lambda settings: True)
    assert graphiti._openai(Settings(openai_api_key="k")).api_key == "k"


def test_the_graph_stays_untraced_until_the_masked_client_is_built(monkeypatch):
    monkeypatch.setattr(graphiti, "ensure_tracing", lambda settings: False)
    assert graphiti._openai(Settings(openai_api_key="k")) is None


def test_a_langfuse_fault_never_stops_the_graph(monkeypatch):
    import langfuse

    class BrokenClient:
        def start_as_current_observation(self, **kwargs):
            raise RuntimeError("sdk fault")

    monkeypatch.setattr(graphiti, "ensure_tracing", lambda settings: True)
    monkeypatch.setattr(langfuse, "get_client", lambda: BrokenClient())
    with graphiti.traced("graph_add_episode", inputs={}, session_id="s") as done:
        done({"facts": 1})


def test_a_failing_span_update_is_swallowed(monkeypatch):
    import langfuse

    class Span:
        def update(self, **kwargs):
            raise RuntimeError("sdk fault")

    class Client:
        @contextmanager
        def start_as_current_observation(self, **kwargs):
            yield Span()

    @contextmanager
    def attributes(**kwargs):
        yield

    monkeypatch.setattr(graphiti, "ensure_tracing", lambda settings: True)
    monkeypatch.setattr(langfuse, "get_client", lambda: Client())
    monkeypatch.setattr(langfuse, "propagate_attributes", attributes)
    with graphiti.traced("graph_add_episode", inputs={}, session_id="s") as done:
        done({"facts": 1})


def test_traced_lets_an_extraction_error_through(monkeypatch):
    monkeypatch.setattr(graphiti, "ensure_tracing", lambda settings: False)
    with pytest.raises(ValueError), graphiti.traced("graph_add_episode", inputs={}, session_id="s"):
        raise ValueError("extraction failed")


async def test_flushing_traces_runs_off_the_event_loop(monkeypatch):
    import threading

    from app.integrations import tracing

    seen = []
    monkeypatch.setattr(graphiti, "get_settings", lambda: Settings(langfuse_public_key="pk", langfuse_secret_key="sk"))
    monkeypatch.setattr(tracing, "flush_traces", lambda: seen.append(threading.current_thread()))
    await graphiti.flush_traces()
    assert seen and seen[0] is not threading.main_thread()


async def test_flushing_is_skipped_without_langfuse(monkeypatch):
    from app.integrations import tracing

    monkeypatch.setattr(graphiti, "get_settings", lambda: Settings())
    monkeypatch.setattr(tracing, "flush_traces", lambda: pytest.fail("flushed without Langfuse"))
    await graphiti.flush_traces()


async def test_each_episode_is_traced_with_what_it_dropped(monkeypatch):
    seen = {}

    @contextmanager
    def traced(name, *, inputs, session_id):
        seen.update(name=name, inputs=inputs, session_id=session_id)
        yield lambda output: seen.update(output=output)

    async def fake_extract(client, pool, **kwargs):
        return {"entities": [{"name": "A"}], "facts": ["f"], "dropped_facts": ["X: y"], "unmapped": ["Theme: z"]}

    async def no_flush():
        return None

    monkeypatch.setattr(graphiti, "traced", traced)
    monkeypatch.setattr(graphiti, "flush_traces", no_flush)
    monkeypatch.setattr(graph_search, "_extract", fake_extract)
    await graph_search.extract(None, None, name="doc#1", text="abc", source_description="d", group_id="g",
                               vocab={}, mark={"sangam_source": "source-archive/doc"})
    assert seen["name"] == "graph_add_episode" and seen["session_id"] == "source-archive/doc"
    assert seen["inputs"]["chars"] == 3
    assert seen["output"] == {"entities": 1, "facts": 1, "dropped_facts": ["X: y"], "unmapped": ["Theme: z"]}
