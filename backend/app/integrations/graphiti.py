"""Graphiti temporal knowledge graph over Neo4j."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable, Iterator
from contextlib import ExitStack, contextmanager
from typing import Any

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)

# Set by the lifespan (like app.db.pool); None means graph features are off.
client = None


def graph_status(settings: Settings) -> str:
    if not settings.neo4j_uri:
        return "NEO4J_URI is not set"
    if not settings.openai_api_key:
        return "OPENAI_API_KEY is not set (Graphiti needs it for embeddings/extraction)"
    return "ok"


async def open_graph(settings: Settings):
    """Initialise the Graphiti client, or return None with a logged reason."""
    global client
    status = graph_status(settings)
    if status != "ok":
        logger.warning("Knowledge graph disabled: %s", status)
        return None
    # Imported lazily so the app still boots if graph deps are missing.
    from graphiti_core import Graphiti
    from graphiti_core.cross_encoder.openai_reranker_client import OpenAIRerankerClient
    from graphiti_core.driver.neo4j_driver import Neo4jDriver
    from graphiti_core.embedder.openai import OpenAIEmbedder
    from graphiti_core.llm_client import LLMConfig, OpenAIClient

    graphiti = None
    try:
        database = await _home_database(settings)
        driver = Neo4jDriver(settings.neo4j_uri, settings.neo4j_user, settings.neo4j_password, database=database)
        openai = await asyncio.to_thread(_openai, settings)
        llm = OpenAIClient(config=LLMConfig(api_key=settings.openai_api_key, model=settings.graph_model,
                                            small_model=settings.graph_small_model), client=openai)
        clients = {"embedder": OpenAIEmbedder(client=openai),
                   "cross_encoder": OpenAIRerankerClient(client=openai)} if openai else {}
        graphiti = Graphiti(graph_driver=driver, llm_client=llm, **clients)
        await graphiti.build_indices_and_constraints()
    except Exception as exc:  # noqa: BLE001 - the graph is optional; a bad connection must not stop the app
        logger.warning("Knowledge graph disabled: could not open %s: %s", settings.neo4j_uri, exc)
        if graphiti is not None:
            await graphiti.close()
        return None
    client = graphiti
    logger.info("Knowledge graph ready: neo4j=%s database=%s", settings.neo4j_uri, database)
    return graphiti


def _openai(settings: Settings) -> Any:
    """Langfuse's OpenAI client when tracing is set, so each extraction call shows its time, tokens and cost."""
    if not ensure_tracing(settings):
        return None
    try:
        from langfuse.openai import AsyncOpenAI

        return AsyncOpenAI(api_key=settings.openai_api_key)
    except Exception:
        logger.warning("Langfuse OpenAI client unavailable; the graph runs untraced", exc_info=True)
        return None


def ensure_tracing(settings: Settings) -> bool:
    """Build the masked Langfuse client before any graph call: the first client built wins, unmasked or not."""
    if not settings.langfuse_enabled:
        return False
    from app.integrations.tracing import configure_langfuse

    return configure_langfuse(settings)


def _no_output(_output: Any) -> None:
    return None


@contextmanager
def traced(name: str, *, inputs: dict[str, Any], session_id: str) -> Iterator[Callable[[Any], None]]:
    """One Langfuse trace around graph work no agent runs; yields a setter for its output. Never raises for telemetry."""
    stack = ExitStack()
    set_output = _no_output
    try:
        if ensure_tracing(get_settings()):
            from langfuse import get_client, propagate_attributes

            from app.integrations.tracing import GRAPH_TAG

            span = stack.enter_context(get_client().start_as_current_observation(
                name=name, as_type="span", input=inputs))
            stack.enter_context(propagate_attributes(session_id=session_id, trace_name=name, tags=[GRAPH_TAG]))

            def set_output(output: Any) -> None:
                try:
                    span.update(output=output)
                except Exception:
                    logger.debug("Langfuse span output not set", exc_info=True)
    except Exception:
        logger.warning("Langfuse tracing failed to start; this graph call runs untraced", exc_info=True)
    try:
        yield set_output
    except BaseException as exc:
        _close(stack, type(exc), exc, exc.__traceback__)
        raise
    _close(stack, None, None, None)


def _close(stack: ExitStack, *exc: Any) -> None:
    try:
        stack.__exit__(*exc)
    except Exception:
        logger.debug("Langfuse span did not close cleanly", exc_info=True)


async def _home_database(settings: Settings) -> str:
    """Aura names its database after the instance, not 'neo4j', so ask the server which one is home."""
    from neo4j import AsyncGraphDatabase

    async with AsyncGraphDatabase.driver(
        settings.neo4j_uri, auth=(settings.neo4j_user, settings.neo4j_password)
    ) as neo4j_driver:
        records, _, _ = await neo4j_driver.execute_query("CALL db.info() YIELD name RETURN name", database_=None)
    return records[0]["name"]


async def close_graph() -> None:
    global client
    if client is not None:
        await client.close()
        client = None


async def flush_traces() -> None:
    """Send buffered traces off the event loop: the upload blocks, and a chunk's stream must not wait on it."""
    if get_settings().langfuse_enabled:
        from app.integrations.tracing import flush_traces as flush

        await asyncio.to_thread(flush)
