from __future__ import annotations

from typing import Any

from app.repositories.paging import fetch_page

# Any kind of line, so a cited [activity:N] can be named whatever it is; partner-lines holds only partners.
SQL = """
SELECT a.id, a.funder_id, f.slug AS funder_slug, f.name AS funder_name, a.kind, a.fiscal_year, a.amount,
       a.partner_name, a.project_name, o.slug AS partner_org_slug, p.name AS program_name, coalesce(l.name, s.name) AS place_name,
       a.source_name, a.source_url, a.fetched_at,
       COUNT(*) OVER () AS total
FROM funder_activity a
JOIN funders f ON f.id = a.funder_id
LEFT JOIN orgs o ON o.id = a.partner_org_id
LEFT JOIN programs p ON p.id = a.program_id
LEFT JOIN locations l ON l.id = a.location_id
LEFT JOIN locations s ON s.id = a.state_location_id
WHERE a.is_public AND a.id = ANY(%(ids)s)
ORDER BY a.id
"""


async def list_activity_lines(pool: Any, *, ids: list[int], limit: int, offset: int) -> tuple[list[dict], int]:
    return await fetch_page(pool, SQL, {"ids": ids}, limit=limit, offset=offset)
