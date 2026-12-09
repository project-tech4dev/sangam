"""Who the Ask arm answers as: staff is the dev user; a steward and a user with no org are planted for the run."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from urllib.parse import urlparse
from uuid import uuid4

import psycopg
from psycopg.rows import dict_row

from app.core.security import DEV_USER, CurrentUser

PERSONAS = ("staff", "steward", "no_org")
LOCAL_HOSTS = ("localhost", "127.0.0.1", "postgres")

Who = tuple[str, str | None]


def who(case: dict) -> Who:
    """(persona, org slug); only a steward belongs to an org, so only theirs keeps the slug."""
    persona = case.get("persona", "staff")
    if persona not in PERSONAS:
        raise ValueError(f"case {case.get('id')}: unknown persona {persona!r}; choose from {PERSONAS}")
    return persona, case.get("org") if persona == "steward" else None


@contextmanager
def planted(dsn: str, wanted: set[Who]) -> Iterator[dict[Who, CurrentUser]]:
    """A user per persona, deleted afterwards; never on a shared database, where the rows would be real."""
    users: dict[Who, CurrentUser] = {w: DEV_USER for w in wanted if w[0] == "staff"}
    others = sorted(w for w in wanted if w[0] != "staff")
    if not others:
        yield users
        return
    if urlparse(dsn).hostname not in LOCAL_HOSTS:
        raise RuntimeError(f"personas {sorted({p for p, _ in others})} plant users; run them on the local database")
    domain = f"eval-{uuid4().hex[:8]}.local"
    with psycopg.connect(dsn, autocommit=True, row_factory=dict_row) as conn:
        try:
            for persona, org in others:
                auth = uuid4()
                email = f"{persona}-{auth.hex[:8]}@{domain}"
                uid = conn.execute(
                    "INSERT INTO users (email, auth_user_id) VALUES (%s, %s) RETURNING id", (email, auth),
                ).fetchone()["id"]
                if persona == "steward":
                    row = conn.execute(
                        "SELECT id FROM orgs WHERE slug = %s" if org else "SELECT id FROM orgs ORDER BY id LIMIT 1",
                        (org,) if org else (),
                    ).fetchone()
                    if row is None:
                        raise ValueError(f"no org with slug {org!r} for the steward")
                    conn.execute(
                        "INSERT INTO org_members (user_id, org_id, role) VALUES (%s, %s, 'steward')", (uid, row["id"]))
                users[(persona, org)] = CurrentUser(id=uid, is_staff=False, auth_user_id=auth, email=email)
            yield users
        finally:
            # org_members goes with its user (ON DELETE CASCADE).
            conn.execute("DELETE FROM users WHERE email LIKE %s", (f"%@{domain}",))
