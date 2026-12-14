"""make pool-worker: claim a pool's rows in rank order and research each with Scout, within the settings' limits.
The funder pool by default; another pool passes its PoolSpec, job and request to main()."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import signal
import socket
import time
from collections.abc import Awaitable, Callable
from typing import Any

from langchain_core.messages import ToolMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from app.core.config import Settings, get_settings
from app.core.logging import configure_logging
from app.core.security import chat_scope
from app.db import pool as db_pool
from app.db.checkpointer import make_pool
from app.ingest.agent import build_ingest_agent
from app.ingest.pool import job, queue
from app.ingest.pool.spec import FUNDER, PoolSpec
from app.ingest.reading import fetch
from app.ingest.reading.search_health import HEALTH
from app.ingest.research.contract import MCA_LOADED
from app.integrations.tracing import configure_langfuse, flush_traces

TICK_SECONDS = 60
# One funder is 10-20 min of reading; past this the attempt counts as failed and the row retries.
RUN_TIMEOUT_SECONDS = 1800
# On SIGTERM running jobs get this long before they are cut off and put back to pending.
SHUTDOWN_GRACE_SECONDS = int(os.environ.get("POOL_SHUTDOWN_GRACE_SECONDS") or 120)
# One job peaked near 940 MiB, so raise POOL_WORKER_MEM_LIMIT with this: about 1g per job.
MAX_JOBS = int(os.environ.get("POOL_MAX_JOBS") or 2)
# Scout reads the open web and Sangam's library, as "Only public websites" plus the library on the sources card.
SOURCES = {"web": True, "library": True, "vault_org": None, "vault_docs": [], "staff_paths": []}


def request(row: dict[str, Any]) -> str:
    """What a staff member would type into Scout for one pooled funder; a new one saves itself (AutoSave)."""
    signals = row["signals"] or {}
    lines = [f"Research the funder {row['name']} ({row['category'].replace('_', ' ')}), as published by its source."]
    if aliases := signals.get("aliases"):
        lines.append(f"It is also known as: {', '.join(aliases) if isinstance(aliases, list) else aliases}.")
    if parent := signals.get("parent_name"):
        lines.append(f"Its parent is {parent}.")
    if row.get("cin"):
        lines.append(f"Its CIN is {row['cin']}.")
    if iati := signals.get("iati_org_id"):
        lines.append(f"It publishes to IATI as {iati}.")
    if ein := signals.get("ein"):
        lines.append(f"It is a US private foundation, EIN {ein}.")
        if grants := signals.get("irs_india_grants"):
            lines.append(f"Its IRS 990-PF returns list {grants} grants to India "
                         f"totalling USD {signals.get('irs_india_usd', 0):,}.")
    if "mca_csr" in (signals.get("sources") or []):
        lines += mca_lines(row.get("csr_spend_3y_avg_cr"), signals)
    lines.append("No staff files are chosen for this run: do not call read_source_rows, and a staff file is never a gap.")
    lines.append("Research this one organisation only and report back.")
    return " ".join(lines)


def mca_lines(avg: Any, signals: dict[str, Any]) -> list[str]:
    """What the MCA export already says, and that its yearly figures load separately (make csr-funder-data)."""
    lines = []
    try:
        spend = float(avg)
    except (TypeError, ValueError):
        spend = 0
    if spend > 0:
        year = signals.get("last_india_year")
        lines.append(f"Its MCA CSR filings average ₹{spend:.2f} crore a year over three years"
                     + (f", the latest for {year}." if year else "."))
    if isinstance(themes := signals.get("themes"), list) and themes:
        lines.append(f"MCA lists its CSR work under: {', '.join(map(str, themes))}.")
    lines.append("Sangam loads its yearly statutory CSR figures from MCA data separately: do not look for them on "
                 "mca.gov.in or csr.gov.in. Record CSR spend its own annual report states; otherwise one csr_spend gap "
                 f'for every year, reason not_reached, detail "{MCA_LOADED}".')
    return lines


def summaries(state: dict[str, Any]) -> list[dict[str, Any]]:
    """Each researcher's summary, from the supervisor's task results."""
    found = []
    for m in state.get("messages", []):
        if isinstance(m, ToolMessage) and m.name == "task" and isinstance(m.content, str):
            try:
                parsed = json.loads(m.content)
            except ValueError:
                continue
            if isinstance(parsed, dict) and parsed.get("slug"):
                found.append(parsed)
    return found


Process = Callable[[Any, dict[str, Any], job.Research], Awaitable[tuple[str, str | None]]]


class Scout:
    """One Import agent for the worker's life; each row is its own thread."""

    spec: PoolSpec = FUNDER
    ask: Callable[[dict[str, Any]], str] = staticmethod(request)

    def __init__(self, settings: Settings, spec: PoolSpec = FUNDER,
                 ask: Callable[[dict[str, Any]], str] = request) -> None:
        self.spec, self.ask = spec, ask
        self.saver = InMemorySaver()
        self.graph = build_ingest_agent(settings, self.saver)

    async def research(self, row: dict[str, Any]) -> list[dict[str, Any]]:
        chat_scope.set(job.WORKER)
        thread = f"{self.spec.thread}-{row[self.spec.key]}-{row['attempts']}"
        config = {"configurable": {"thread_id": thread}, "metadata": {"langfuse_session_id": thread}}
        try:
            return await asyncio.wait_for(self._until_done(self.ask(row), config), timeout=RUN_TIMEOUT_SECONDS)
        finally:
            self.saver.delete_thread(thread)  # a finished row's messages would otherwise stay for the worker's life

    async def _until_done(self, text: str, config: dict[str, Any]) -> list[dict[str, Any]]:
        state = await self.graph.ainvoke({"messages": [("user", text)]}, config=config)
        for _ in range(3):
            if not state.get("__interrupt__"):
                return summaries(state)
            paused_on = [a.get("name") for i in state["__interrupt__"]
                         for a in (i.value or {}).get("action_requests", [])]
            if paused_on != ["choose_sources"]:
                raise RuntimeError(f"Scout paused on {paused_on}, which the worker never answers")
            decision = {"type": "edit", "edited_action": {"name": "choose_sources", "args": SOURCES}}
            state = await self.graph.ainvoke(Command(resume={"decisions": [decision]}), config=config)
        raise RuntimeError("Scout kept pausing after its sources were chosen")


async def run_one(pool: Any, row: dict[str, Any], research: job.Research, *,
                  spec: PoolSpec = FUNDER, process: Process | None = None) -> None:
    log = logging.getLogger(spec.name)
    started = time.monotonic()
    try:
        status, error = await (process or job.process)(pool, row, research)
    except asyncio.CancelledError:
        async with pool.connection() as conn:
            await queue.finish(conn, row, "pending", error="stopped by worker shutdown", refund=True, spec=spec)
        log.info("finish %s=%s status=pending seconds=%.0f error=shutdown",
                 spec.key, row[spec.key], time.monotonic() - started)
        raise
    except Exception as exc:  # noqa: BLE001 - one row's failure never stops the worker
        error = f"{type(exc).__name__}: {exc}"
        async with pool.connection() as conn:
            status = await queue.fail(conn, row, error, spec=spec)
    finally:
        flush_traces()
    log.info("finish %s=%s status=%s seconds=%.0f error=%s",
             spec.key, row[spec.key], status, time.monotonic() - started, error)


async def tick(pool: Any, worker_id: str, research: job.Research, running: set[asyncio.Task], *,
               spec: PoolSpec = FUNDER, process: Process | None = None) -> None:
    log = logging.getLogger(spec.name)
    settings = get_settings()
    if pruned := await asyncio.to_thread(fetch.prune_downloads, settings.downloads_max_age_min):
        log.info("pruned downloads=%d", pruned)
    free = await asyncio.to_thread(fetch.free_disk_mb)
    if free < settings.pool_min_free_disk_mb:  # a full disk reads as a gap in every source, so claim nothing
        log.warning("heartbeat paused: low disk free=%d MB running=%d", free, len(running))
        return
    if HEALTH.down and not await HEALTH.recovered(settings.tavily_api_key):  # empty research still costs ~$1 a row
        why = "credit or key, restart the worker once fixed" if HEALTH.needs_a_person else "outage, retrying"
        log.warning("heartbeat paused: web search failing (%s): %s running=%d", why, HEALTH.last_error, len(running))
        return
    async with pool.connection() as conn:
        enabled = await queue.enabled_settings(conn, spec=spec)
    claimed = 0
    turn = int(time.time() // TICK_SECONDS) % len(enabled) if enabled else 0
    for setting in enabled[turn:] + enabled[:turn]:  # rotated, so one category cannot hold every slot
        room = MAX_JOBS - len(running)
        if room <= 0:
            break
        try:
            async with pool.connection() as conn:
                rows = await queue.claim(conn, setting["category"], worker_id, room, spec=spec)
        except Exception:  # one category failing must not strand rows another already claimed
            log.exception("claim failed category=%s", setting["category"])
            continue
        for row in rows:  # started straight away: a claimed row with no task would sit running until its lock expires
            log.info("claim %s=%s category=%s rank=%s attempt=%s",
                     spec.key, row[spec.key], row["category"], row["rank_in_category"], row["attempts"])
            task = asyncio.create_task(run_one(pool, row, research, spec=spec, process=process))
            running.add(task)
            task.add_done_callback(running.discard)
        claimed += len(rows)
    log.info("heartbeat enabled=%s running=%d claimed=%d",
             ",".join(s["category"] for s in enabled) or "-", len(running), claimed)


async def main(spec: PoolSpec = FUNDER, process: Process | None = None,
               ask: Callable[[dict[str, Any]], str] = request) -> int:
    if spec is not FUNDER and (process is None or ask is request):
        raise ValueError(f"{spec.name} needs its own process and ask; the defaults are the funder pool's")
    log = logging.getLogger(spec.name)
    configure_logging()
    settings = get_settings()
    configure_langfuse(settings)
    pool = make_pool(settings.database_url)
    await pool.open()
    db_pool.pool = pool  # Scout's tools read it through get_pool()
    worker_id = f"{socket.gethostname()}:{os.getpid()}"
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, stop.set)
    running: set[asyncio.Task] = set()
    scout: Scout | None = None

    async def research(row: dict[str, Any]) -> list[dict[str, Any]]:
        nonlocal scout
        scout = scout or Scout(settings, spec, ask)  # built on first use, so an idle worker never loads the agent
        return await scout.research(row)

    log.info("start worker=%s", worker_id)
    try:
        while not stop.is_set():
            try:
                await tick(pool, worker_id, research, running, spec=spec, process=process)
            except Exception:  # a database blip skips one tick, not the worker
                log.exception("tick failed")
            try:
                await asyncio.wait_for(stop.wait(), timeout=TICK_SECONDS)
            except TimeoutError:
                pass
        log.info("stopping: %d running, waiting up to %ss", len(running), SHUTDOWN_GRACE_SECONDS)
        if running:
            _, late = await asyncio.wait(set(running), timeout=SHUTDOWN_GRACE_SECONDS)
            for task in late:
                task.cancel()
            await asyncio.gather(*late, return_exceptions=True)
    finally:
        db_pool.pool = None
        await pool.close()
        flush_traces()
    log.info("stopped worker=%s", worker_id)
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
