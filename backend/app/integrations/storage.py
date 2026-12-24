"""Supabase Storage: the provenance archive, and the org Doc Vault.

The only module that talks to Storage. Optional, like the graph and Langfuse:
with SUPABASE_URL or SUPABASE_SERVICE_KEY unset every call is a no-op that logs
once, and research, promotion and the API carry on unchanged.

Nothing here raises. A Storage outage must not abort a research run or a
promotion — callers treat a None as "not archived" and write a null column.

The service-role key bypasses row-level security entirely, which is why it
stays server-side and the browser is only ever handed a short-lived signed URL.
"""

from __future__ import annotations

import hashlib
import logging
import re
import uuid
from pathlib import Path
from typing import Any

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

SOURCE_ARCHIVE = "source-archive"
ORG_VAULT = "org-vault"
# Staff-only workbooks, uploaded by scripts/upload_staff_source.py or the dashboard; 0032 creates it at 100 MB.
STAFF_SOURCES = "staff-sources"
BUCKETS: tuple[str, ...] = (SOURCE_ARCHIVE, ORG_VAULT, STAFF_SOURCES)
TRASH = "trash/"
# What the Doc Vault takes, by extension, and the type it is stored as; 0055 holds org-vault to these.
VAULT_TYPES: dict[str, str] = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".csv": "text/csv",
    ".md": "text/markdown",
    ".txt": "text/plain",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}

# Every bucket's ceiling (0083 sets all three), checked before an upload so an oversized file fails with a readable line.
MAX_ARCHIVE_BYTES = 100 * 1024 * 1024
TIMEOUT_SECONDS = 120
SIGNED_URL_TTL_SECONDS = 600
# Supabase fixes this one: a signed upload URL is valid for two hours.
UPLOAD_URL_TTL_SECONDS = 7200
# A brief is linked from a rendered page, so the link has to outlive the visit.
BRIEF_URL_TTL_SECONDS = 3600

_warned = False


def safe_name(name: str) -> str:
    # Strip any directory components and shell-unfriendly characters so the
    # agent can never write outside the downloads folder.
    name = Path(name).name
    name = re.sub(r"[^A-Za-z0-9._-]", "_", name)
    if len(name) > 120:
        _, dot, ext = name.rpartition(".")
        keep = f".{ext}" if dot and len(ext) <= 10 else ""
        name = name[: 120 - len(keep)] + keep
    return name or "download"


def _disabled() -> bool:
    """True when Storage is off. Says so once, not once per document."""
    global _warned
    if get_settings().storage_enabled:
        return False
    if not _warned:
        _warned = True
        logger.info(
            "Supabase Storage disabled (SUPABASE_URL / SUPABASE_SERVICE_KEY unset): "
            "documents are not archived and storage_path stays null"
        )
    return True


def _client() -> httpx.AsyncClient:
    settings = get_settings()
    key = settings.supabase_service_key
    return httpx.AsyncClient(
        base_url=settings.supabase_url.rstrip("/") + "/storage/v1",
        headers={"Authorization": f"Bearer {key}", "apikey": key},
        timeout=TIMEOUT_SECONDS,
    )


def _bucket(bucket: str) -> str:
    """The bucket's real name in Storage; rows and callers only ever see the plain one."""
    return bucket + get_settings().bucket_suffix


def qualify(bucket: str, key: str) -> str:
    """What goes in `documents.storage_path`: the bucket and the key together.

    One column has to say which of the two buckets an object is in, and
    inferring it from `is_public` would be a guess that happens to be right
    today. `<bucket>/<key>` is self-describing.
    """
    return f"{bucket}/{key}"


def split(storage_path: str) -> tuple[str, str] | None:
    """`documents.storage_path` back into (bucket, key). None if it is not one
    of ours — a path we did not write is not one we will hand out a URL for.
    """
    bucket, _, key = storage_path.partition("/")
    # Dot and empty segments are normalised away by the HTTP client, so they could cross buckets.
    if not key or bucket not in BUCKETS or any(seg in ("", ".", "..") for seg in key.split("/")):
        return None
    return bucket, key


def owned_split(storage_path: str | None, *, org_id: int | None, is_public: bool) -> tuple[str, str] | None:
    """`split`, refusing a path the row cannot own: another org's vault folder, or a staff file on an org's row."""
    parts = split(storage_path or "")
    if parts is None:
        return None
    bucket, key = parts
    if bucket == ORG_VAULT and (org_id is None or key.partition("/")[0] != str(org_id)):
        return None
    if bucket == STAFF_SOURCES and (org_id is not None or is_public):
        return None
    return parts


def url_prefix(source_url: str) -> str:
    """The folder a source URL's archived versions live under.

    Derived from the URL rather than the entity because `fetch_document` runs
    during research, and a funder_id does not exist until `resolve_funder` runs
    at promotion. The entity link lives in `documents.funder_id`, not the path.
    """
    return hashlib.sha256(source_url.encode()).hexdigest()[:12]


def archive_key(source_url: str, data: bytes, filename: str | None = None) -> str:
    """The key an object gets at FETCH time, when we do not yet know whose it is.

    `<url-hash>/<content-sha256>-<name>` — URL for the folder, content for the file.

    Both halves earn their place. The URL hash means two sources both called
    `report.pdf` stop overwriting each other, which they do on disk today. The
    content hash means a funder republishing at the same URL next year adds a
    version instead of replacing the bytes a finding was read from - the exact
    provenance failure this archive exists to prevent.

    The content half is the full digest, not a prefix, because promotion reads
    it straight back out of the key into `documents.content_hash`, and every
    other content_hash in the catalog is a full sha256 (see `_provenance`). A
    long key is a fair price for a column that means the same thing everywhere.
    """
    name = safe_name(filename or source_url.split("?")[0].rstrip("/").rsplit("/", 1)[-1])
    return f"{url_prefix(source_url)}/{content_hash(data)}-{name}"


def content_hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def hash_from_key(key: str) -> str | None:
    """The content sha256 out of a key built by `archive_key`, or None.

    None matters: a key written by any other route has no hash to report, and
    guessing one would put a wrong value in a provenance column. Read it before
    `catalog_key` renames the object — the readable name does not carry it.
    """
    head = Path(key).name.split("-", 1)[0]
    return head if len(head) == 64 and all(c in "0123456789abcdef" for c in head) else None


def filename_from_key(key: str) -> str:
    """The publisher's own filename, with any content hash stripped off."""
    name = Path(key).name
    return name.split("-", 1)[1] if hash_from_key(key) else name


def _year(as_of: str | None) -> str:
    """`FY2023-24` -> `2023-24`. Empty when the source did not say."""
    if not as_of:
        return ""
    digits = re.sub(r"[^0-9-]", "", as_of).strip("-")
    return digits if re.fullmatch(r"\d{4}(-\d{2,4})?", digits or "") else ""


def catalog_key(
    entity_slug: str, as_of: str | None, filename: str, suffix: str = "",
    prefix: str = "funders",
) -> str:
    """The key an object gets once PROMOTION knows which entity it belongs to.

    `<funders|orgs>/<slug>/<year>-<publisher's filename>`, which is browsable,
    sorts by year within an entity, and keeps the name the publisher itself
    used so a row can be matched back to its source by eye.

    The year and the funder both come from the catalog, so this cannot be built
    at fetch time — `fetch_document` runs during research and `resolve_funder`
    does not run until promotion. Hence two keys and a move between them, and
    hence a useful signal: anything left under a hash folder was fetched and
    never cited by a finding.

    `suffix` disambiguates the rare collision — same funder, same year, same
    published filename, different bytes.
    """
    stem, dot, ext = safe_name(filename).rpartition(".")
    base = f"{stem}{'-' + suffix if suffix else ''}{dot}{ext}" if dot else (
        f"{safe_name(filename)}{'-' + suffix if suffix else ''}"
    )
    year = _year(as_of)
    return f"{prefix}/{safe_name(entity_slug)}/{year + '-' if year else ''}{base}"


def brief_key(slug: str) -> str:
    """Where an entity's rendered research brief lives.

    Alongside the sources rather than in a bucket of its own: same access rule
    — any signed-in user may read it — and a bucket is a boundary between
    access rules, not a filing cabinet.

    Unlike the two keys above this one is an identity, not a digest. It is the
    same key every time the brief is regenerated, which is why `render_docs`
    uploads it with `replace=True`.
    """
    return f"entities/{safe_name(slug)}.md"


class BriefUnreachable(Exception):
    """Storage failed, so whether a brief is published is not known."""


async def brief_link(slug: str) -> str | None:
    """A signed link to an entity's published research brief; None when storage is off or none is published."""
    # Signed straight away: a listing returns only the 100 newest briefs, and Storage refuses to sign a missing file.
    if _disabled():
        return None
    try:
        async with _client() as client:
            response = await client.post(f"/object/sign/{_bucket(SOURCE_ARCHIVE)}/{brief_key(slug)}",
                                         json={"expiresIn": BRIEF_URL_TTL_SECONDS})
        if _is_missing(response):
            return None
        response.raise_for_status()
        path = response.json()["signedURL"]
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
        raise BriefUnreachable(slug) from exc
    return get_settings().supabase_url.rstrip("/") + "/storage/v1" + path


async def move(bucket: str, source: str, destination: str) -> bool:
    """Rename an object in place. False on any failure, never raises.

    A failed move is not a failed promotion: the object is still archived under
    its fetch-time key, and the caller records whichever key is real.
    """
    if _disabled():
        return False
    try:
        async with _client() as client:
            response = await client.post(
                "/object/move",
                json={"bucketId": _bucket(bucket), "sourceKey": source, "destinationKey": destination},
            )
        response.raise_for_status()
    except httpx.HTTPError as exc:
        logger.warning(
            "moving %s/%s to %s failed (%s: %s)", _bucket(bucket), source, destination,
            type(exc).__name__, exc,
        )
        return False
    return True


async def remove(bucket: str, keys: list[str]) -> bool:
    """Delete objects. True once Storage accepts it (a key already gone counts); False on any failure."""
    if _disabled():
        return False
    try:
        async with _client() as client:
            response = await client.request("DELETE", f"/object/{_bucket(bucket)}", json={"prefixes": keys})
        response.raise_for_status()
    except httpx.HTTPError as exc:
        logger.warning("removing %s from %s failed (%s: %s)", keys, _bucket(bucket), type(exc).__name__, exc)
        return False
    return True


def trash_key(key: str) -> str:
    """Where a deleted document's file waits for a restore; no org's folder, so nothing serves it."""
    return TRASH + key


async def trash(bucket: str, keys: list[str]) -> bool:
    """Move objects under trash/ instead of deleting them. A key already gone counts, as in remove().

    On any other failure the keys already moved go back, and it is False.
    """
    if _disabled():
        return False
    moved: list[str] = []
    try:
        async with _client() as client:
            for key in keys:
                body = {"bucketId": _bucket(bucket), "sourceKey": key, "destinationKey": trash_key(key)}
                response = await client.post("/object/move", json=body)
                if _is_duplicate(response):
                    (await client.request("DELETE", f"/object/{_bucket(bucket)}", json={"prefixes": [trash_key(key)]})
                     ).raise_for_status()
                    response = await client.post("/object/move", json=body)
                if _is_missing(response):
                    continue
                response.raise_for_status()
                moved.append(key)
    except httpx.HTTPError as exc:
        logger.warning("moving %s in %s to the trash failed (%s: %s)", keys, _bucket(bucket), type(exc).__name__, exc)
        for key in moved:
            await move(bucket, trash_key(key), key)
        return False
    return True


def _is_missing(response: httpx.Response) -> bool:
    """Whether Storage refused because the object is not there; like a duplicate, it may come back as a 400."""
    if response.status_code not in (400, 404):
        return False
    try:
        body = response.json()
    except ValueError:
        return response.status_code == 404
    if not isinstance(body, dict):
        return response.status_code == 404
    return str(body.get("statusCode")) == "404" or body.get("error") in ("not_found", "NoSuchKey")


def _is_duplicate(response: httpx.Response) -> bool:
    """Whether a rejected upload was rejected for already being there.

    Measured against the live API, not assumed: Supabase answers a duplicate
    with **HTTP 400** and `{"statusCode":"409","error":"Duplicate",
    "code":"KeyAlreadyExists"}` in the body. Matching on the transport status
    alone logged every re-fetch of a document as an archiving failure.
    """
    if response.status_code not in (400, 409):
        return False
    try:
        body = response.json()
    except ValueError:
        return response.status_code == 409
    if not isinstance(body, dict):
        return response.status_code == 409
    return (
        str(body.get("statusCode")) == "409"
        or body.get("error") == "Duplicate"
        or body.get("code") == "KeyAlreadyExists"
    )


async def upload(
    bucket: str, key: str, data: bytes, content_type: str, *, replace: bool = False,
    max_bytes: int = MAX_ARCHIVE_BYTES,
) -> str | None:
    """Store bytes and return the key, or None if it did not happen.

    Defaults to no overwrite, so re-archiving content already there is a
    duplicate rather than a replacement — and a duplicate counts as success,
    because the object is present either way and the key is content-addressed.

    `replace=True` is for keys that are an identity rather than a digest: a
    rendered brief lives at `entities/<slug>.md` forever and is meant to be
    rewritten every time the research behind it changes.
    """
    if _disabled():
        return None
    if len(data) > max_bytes:
        logger.warning(
            "not archiving %s: %.1f MB exceeds the %d MB bucket limit",
            key, len(data) / 1024 / 1024, max_bytes // 1024 // 1024,
        )
        return None
    try:
        async with _client() as client:
            response = await client.post(
                f"/object/{_bucket(bucket)}/{key}",
                content=data,
                headers={"Content-Type": content_type or "application/octet-stream",
                         "x-upsert": "true" if replace else "false"},
            )
        if _is_duplicate(response):
            return key
        response.raise_for_status()
    except httpx.HTTPError as exc:
        logger.warning("archiving %s/%s failed (%s: %s)", _bucket(bucket), key, type(exc).__name__, exc)
        return None
    return key


async def list_prefix(bucket: str, prefix: str, limit: int = 20) -> list[dict[str, Any]]:
    """Objects under a folder, newest first. Empty on any failure."""
    if _disabled():
        return []
    try:
        async with _client() as client:
            response = await client.post(
                f"/object/list/{_bucket(bucket)}",
                json={"prefix": prefix, "limit": limit,
                      "sortBy": {"column": "created_at", "order": "desc"}},
            )
        response.raise_for_status()
        found = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("listing %s/%s failed (%s: %s)", _bucket(bucket), prefix, type(exc).__name__, exc)
        return []
    return found if isinstance(found, list) else []


LIST_PAGE = 100
LIST_MAX_FILES = 1000


async def list_all(bucket: str, prefix: str = "") -> list[dict[str, Any]]:
    """Every file under a prefix, folders walked, as {key, size, updated_at}. Empty on any failure."""
    if _disabled():
        return []
    folder, _, name = prefix.strip("/").rpartition("/")
    if Path(name).suffix:  # a prefix naming one file lists just that file, not its whole folder
        return await _one_file(bucket, folder, name)
    files: list[dict[str, Any]] = []
    folders = [prefix.strip("/")]
    try:
        async with _client() as client:
            while folders and len(files) < LIST_MAX_FILES:
                folder = folders.pop()
                offset = 0
                while True:
                    response = await client.post(
                        f"/object/list/{_bucket(bucket)}",
                        json={"prefix": folder, "limit": LIST_PAGE, "offset": offset,
                              "sortBy": {"column": "name", "order": "asc"}},
                    )
                    response.raise_for_status()
                    page = response.json()
                    if not isinstance(page, list):
                        break
                    for entry in page:
                        key = f"{folder}/{entry['name']}" if folder else entry["name"]
                        if entry.get("id") is None:  # a folder: Storage lists it without an id
                            folders.append(key)
                        elif not entry["name"].startswith("."):  # .emptyFolderPlaceholder
                            meta = entry.get("metadata") or {}
                            files.append({"key": key, "size": meta.get("size"),
                                          "updated_at": entry.get("updated_at")})
                    if len(page) < LIST_PAGE:
                        break
                    offset += LIST_PAGE
    except (httpx.HTTPError, ValueError, KeyError) as exc:
        logger.warning("listing %s/%s failed (%s: %s)", _bucket(bucket), prefix, type(exc).__name__, exc)
        return []
    return sorted(files, key=lambda f: f["key"])[:LIST_MAX_FILES]


async def _one_file(bucket: str, folder: str, name: str) -> list[dict[str, Any]]:
    """The one file `folder/name` as list_all's single entry, or empty; Storage's search is a substring match."""
    try:
        async with _client() as client:
            response = await client.post(
                f"/object/list/{_bucket(bucket)}",
                json={"prefix": folder, "search": name, "limit": LIST_PAGE, "offset": 0},
            )
        response.raise_for_status()
        page = response.json()
        entry = next((e for e in page if e["name"] == name and e.get("id")), None) if isinstance(page, list) else None
    except (httpx.HTTPError, ValueError, KeyError) as exc:
        logger.warning("finding %s/%s/%s failed (%s: %s)", _bucket(bucket), folder, name, type(exc).__name__, exc)
        return []
    if entry is None:
        return []
    meta = entry.get("metadata") or {}
    key = f"{folder}/{name}" if folder else name
    return [{"key": key, "size": meta.get("size"), "updated_at": entry.get("updated_at")}]


async def archived_key(bucket: str, source_url: str) -> str | None:
    """The newest archived version of a source URL, or None.

    Newest rather than the one a given finding was read from: research and
    promotion run minutes apart, so in practice they are the same object. A
    document re-archived between the two would resolve to the newer version.
    """
    prefix = url_prefix(source_url)
    objects = await list_prefix(bucket, prefix, limit=1)
    if not objects:
        return None
    name = objects[0].get("name")
    return f"{prefix}/{name}" if name else None


async def signed_url(bucket: str, key: str, ttl: int = SIGNED_URL_TTL_SECONDS) -> str | None:
    """A time-limited URL for a private object. None if it could not be made."""
    if _disabled():
        return None
    try:
        async with _client() as client:
            response = await client.post(f"/object/sign/{_bucket(bucket)}/{key}", json={"expiresIn": ttl})
        response.raise_for_status()
        path = response.json().get("signedURL")
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("signing %s/%s failed (%s: %s)", _bucket(bucket), key, type(exc).__name__, exc)
        return None
    if not path:
        return None
    return get_settings().supabase_url.rstrip("/") + "/storage/v1" + path


def vault_key(org_id: int, filename: str) -> str:
    """`<org_id>/<uuid4>-<name>` for the Doc Vault.

    Deliberately NOT content-addressed like `archive_key`, because of who holds
    the bytes. The archive is written by the server, which can hash what it
    just downloaded. A vault upload goes browser → Storage through a signed
    URL, so at the moment the key is minted the backend has never seen the
    file; a content hash there could only be one the client asserted, and a
    provenance column filled from an unverified claim is worse than an empty
    one. `documents.content_hash` is computed server-side afterwards, from the
    bytes we read back to extract the text.

    `<org_id>` first because that is what the RLS policy reads as
    `(storage.foldername(name))[1]::bigint`.
    """
    return f"{org_id}/{uuid.uuid4().hex}-{safe_name(filename)}"


async def signed_upload_url(bucket: str, key: str) -> str | None:
    """A one-shot URL the browser can PUT to, valid two hours.

    This is what keeps file bytes out of the backend: Vercel Functions cap a
    request body at a few MB and an annual report is routinely larger. The
    authorisation decision still happens here — the URL is only minted for a
    caller who passed the membership check.
    """
    if _disabled():
        return None
    try:
        async with _client() as client:
            response = await client.post(f"/object/upload/sign/{_bucket(bucket)}/{key}")
        response.raise_for_status()
        path = response.json().get("url")
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("signing upload %s/%s failed (%s: %s)", _bucket(bucket), key, type(exc).__name__, exc)
        return None
    if not path:
        return None
    return get_settings().supabase_url.rstrip("/") + "/storage/v1" + path


async def download(bucket: str, key: str, max_bytes: int = MAX_ARCHIVE_BYTES) -> bytes | None:
    """Read an object back. None on anything that goes wrong, including a body
    larger than `max_bytes` — extraction reads this into memory.
    """
    if _disabled():
        return None
    try:
        async with _client() as client:
            response = await client.get(f"/object/{_bucket(bucket)}/{key}")
        response.raise_for_status()
    except httpx.HTTPError as exc:
        logger.warning("reading %s/%s failed (%s: %s)", _bucket(bucket), key, type(exc).__name__, exc)
        return None
    if len(response.content) > max_bytes:
        logger.warning("not reading %s/%s: %d bytes", _bucket(bucket), key, len(response.content))
        return None
    return response.content


async def read(bucket: str, key: str) -> bytes | None:
    """An object that is a record: None only when it does not exist, and raises when Storage failed."""
    if _disabled():
        return None
    async with _client() as client:
        response = await client.get(f"/object/{_bucket(bucket)}/{key}")
    # Storage answers a missing object with 400 and a "not_found" body as well as with 404.
    if response.status_code == 404 or (response.status_code == 400 and "not_found" in response.text):
        return None
    response.raise_for_status()
    return response.content


async def stat(bucket: str, key: str) -> dict[str, Any] | None:
    """The object's own record of itself, or None if it is not there.

    Used to confirm an upload actually landed before a documents row claims it
    did — the browser reporting success is not evidence, and a row pointing at
    a missing object is worse than no row.
    """
    prefix, _, name = key.rpartition("/")
    for entry in await list_prefix(bucket, prefix, limit=100):
        if entry.get("name") == name:
            return entry
    return None
