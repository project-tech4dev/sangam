"""The CSRAnalytics workbook into mca_csr_lines, a year at a time; a year whose rows are unchanged is skipped."""

from __future__ import annotations

import asyncio
import collections
import hashlib
import io
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

import openpyxl

from app.integrations import storage

BUCKET = "staff-sources"
KEY = "CSRAnalytics-Report-FY-2014-2025.xlsx"
SOURCE = "MCA CSR data (CSRAnalytics)"
SOURCE_URL = "https://mcacdm.nic.in/csr-data"
VERSION = "mca-load-v1"
CR = Decimal(10_000_000)
FY = re.compile(r"^FY[0-9]{4}-[0-9]{2}$")
# Workbook column -> mca_csr_lines column; the workbook repeats "State", so this goes by position.
TEXT = {1: "company", 2: "company_class", 3: "registered_state", 4: "company_type", 5: "roc", 6: "sub_category",
        7: "listing_status", 12: "s_no", 13: "project", 14: "development_sector", 15: "state", 16: "district",
        19: "mode"}
CRORE = {8: "average_net_profit", 9: "prescribed_csr", 10: "csr_spent", 11: "local_area_spent", 17: "outlay",
         18: "amount_spent"}
COLUMNS = ("line_key", "fiscal_year", *TEXT.values(), *CRORE.values(), "source_name", "source_url",
           "content_hash", "extractor_version")

HASHES = "SELECT fiscal_year, content_hash FROM mca_csr_loads"
DELETE = "DELETE FROM mca_csr_lines WHERE fiscal_year = %s"
INSERT = f"INSERT INTO mca_csr_lines ({', '.join(COLUMNS)}) VALUES ({', '.join(['%s'] * len(COLUMNS))})"
LOGGED = """INSERT INTO mca_csr_loads (fiscal_year, content_hash, rows) VALUES (%s, %s, %s)
ON CONFLICT (fiscal_year) DO UPDATE SET content_hash = excluded.content_hash, rows = excluded.rows, loaded_at = now()"""


def text(x: Any) -> str | None:
    s = re.sub(r"\s+", " ", str(x)).strip() if x is not None else ""
    return s or None


def rupees(x: Any) -> Decimal | None:
    try:
        return Decimal(str(x).strip()) * CR if text(x) else None
    except InvalidOperation:
        return None


def fiscal_year(x: Any) -> str | None:
    fy = "FY" + (text(x) or "")
    return fy if FY.match(fy) else None


def year_hash(rows: list[tuple]) -> str:
    h = hashlib.sha256(VERSION.encode())  # a new loader reloads every year
    for r in rows:
        h.update(repr(r).encode())
    return h.hexdigest()


def lines(rows: list[tuple], content_hash: str) -> dict[str, list[tuple]]:
    """FY -> rows for mca_csr_lines. The key leaves out amounts and counts repeats, so a revised amount keeps it."""
    out: dict[str, list[tuple]] = collections.defaultdict(list)
    seen: collections.Counter = collections.Counter()
    for r in rows:
        r = tuple(r) + (None,) * (20 - len(r))
        fy, company = fiscal_year(r[0]), text(r[1])
        if not fy or not company:
            continue
        base = "\x1f".join([fy, company.lower(), *((text(r[i]) or "").lower() for i in (12, 13, 15, 16))])
        seen[base] += 1
        key = f"{hashlib.md5(base.encode(), usedforsecurity=False).hexdigest()}:{seen[base]}"
        out[fy].append((key, fy, *(text(r[i]) for i in TEXT), *(rupees(r[i]) for i in CRORE),
                        SOURCE, SOURCE_URL, content_hash, VERSION))
    return out


def read_sheets(data: bytes) -> list[list[tuple]]:
    book = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    # Headers fall out in by_year, which keeps only rows that start with a fiscal year.
    return [[r for r in ws.iter_rows(values_only=True) if any(v is not None for v in r)] for ws in book.worksheets]


def by_year(sheets: list[list[tuple]]) -> dict[str, list[tuple]]:
    """Each year's rows from every sheet, since a year can run across two."""
    out: dict[str, list[tuple]] = collections.defaultdict(list)
    for sheet in sheets:
        for r in sheet:
            if fy := fiscal_year(r[0]):
                out[fy].append(r)
    return out


async def load(pool: Any, *, year: str | None = None, path: str | None = None, apply: bool) -> dict[str, Any]:
    if path:
        data = await asyncio.to_thread(Path(path).read_bytes)
    elif (data := await storage.read(BUCKET, KEY)) is None:
        raise SystemExit(f"{BUCKET}/{KEY} is not in storage")
    async with pool.connection() as conn:
        have = {r["fiscal_year"]: r["content_hash"] for r in await (await conn.execute(HASHES)).fetchall()}
    stats: dict[str, Any] = {}
    for fy, raw in sorted(by_year(read_sheets(data)).items()):
        if year and fy != year:
            continue
        h = year_hash(raw)
        if have.get(fy) == h:
            stats[fy] = "unchanged"
            continue
        rows = lines(raw, h).get(fy, [])
        stats[fy] = f"{len(rows)} lines" + ("" if apply else " (dry run)")
        if apply:
            async with pool.connection() as conn, conn.transaction():
                await conn.execute(DELETE, (fy,))
                async with conn.cursor() as cur:
                    await cur.executemany(INSERT, rows)
                await conn.execute(LOGGED, (fy, h, len(rows)))
    if year and year not in stats:
        raise SystemExit(f"{year} is not in the workbook")
    return stats
