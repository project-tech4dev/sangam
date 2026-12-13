"""Resolve a name from a source to a row in the catalog, or to a person's queue."""

from __future__ import annotations

import math
import re
import time
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from typing import Any, Literal

from rapidfuzz import fuzz

from app.ingest.catalog.rows import normalise_cin

Method = Literal["identifier", "exact", "alias", "boilerplate", "website", "trigram", "none"]

# A wide net in SQL, then a strict re-rank on the distinctive part of the name.
TRIGRAM_FLOOR = 0.35
# A state society's registration number ('26', '320/2000') repeats across registrars: never an identity.
UNMATCHABLE_ID_TYPES = frozenset({"reg_no"})
CORE_FLOOR = 0.62


def csr1_key(value: str | None) -> str:
    """A CSR-1 for comparison only: letters and digits, upper case ('CSR 0001', 'csr-0001' and 'CSR0001' agree)."""
    return re.sub(r"[^A-Za-z0-9]", "", value or "").upper()


def csr1_key_sql(column: str) -> str:
    """csr1_key in SQL, for a column or expression."""
    return f"upper(regexp_replace({column}, '[^A-Za-z0-9]', '', 'g'))"


def number_sql(id_type: str, value: str) -> tuple[str, str]:
    """A stored id_value test and its parameter: letters and digits, but a reg_no as spelt, since registrars
    punctuate their numbers apart ('S-1234', 'S/1234')."""
    if id_type in UNMATCHABLE_ID_TYPES:
        return "lower(id_value) = lower(%s)", value
    return f"{csr1_key_sql('id_value')} = %s", csr1_key(value)

# Words that almost every Indian corporate and philanthropic name carries. Left in,
# they dominate the score: "Bata India Limited" and "BASF India Limited" score 0.73
# against each other on the raw string, which is a near-miss for two unrelated firms.
NOISE = frozenset({
    "limited", "ltd", "private", "pvt", "plc", "inc", "llp", "company", "co", "corporation",
    "corp", "india", "indian", "bharat", "foundation", "foundations", "trust", "trusts",
    "charitable", "charities",
    "society", "sansthan", "samiti", "the", "and", "of", "for", "group", "holdings", "enterprises",
})


def core(name: str) -> str:
    """The distinctive part of a name: what is left after the boilerplate."""
    tokens = [t for t in re.findall(r"[a-z0-9]+", name.lower()) if t not in NOISE]
    # Everything was boilerplate ("India Foundation"), so there is nothing to
    # distinguish on - fall back to the full name rather than matching on empty.
    return " ".join(tokens) if tokens else re.sub(r"[^a-z0-9 ]", " ", name.lower()).strip()


def core_similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, core(a), core(b)).ratio()


def same_but_for_boilerplate(a: str, b: str) -> bool:
    """True when two names differ only by corporate boilerplate.

    'Axis Bank' and 'Axis Bank Limited' are one funder, and queueing them as a
    near-miss fragments its years across two rows. But a single-token core is
    not enough: 'Tata Trusts' and 'Tata Foundation' both reduce to 'tata' and
    are different organisations, so there the boilerplate is doing the work of
    telling them apart. Two tokens or more, and it is not.
    """
    tokens_a, tokens_b = core(a).split(), core(b).split()
    return tokens_a == tokens_b and len(tokens_a) >= 2


def close_names(a: str, b: str) -> bool:
    """Worth asking a person: the distinctive part is close and every number agrees.
    "Keystone Foundation" is not close to "Anudip Foundation"; "Mission 2 Million" is not "Mission 1 Million"."""
    return re.findall(r"\d+", a) == re.findall(r"\d+", b) and core_similarity(a, b) >= CORE_FLOOR


def name_key(name: str) -> str:
    """One spelling per CSO name, for comparison only: folds North East/North-East/Northeast, drops 'The' and
    punctuation, keeps bracket content ('Example Trust (North)' and '(South)' are two chapters)."""
    folded = re.sub(r"north[\s\-]*east", "northeast", name.lower())
    return " ".join(t for t in re.findall(r"[a-z0-9]+", folded) if t != "the")


_PAREN = re.compile(r"^(.*\S)\s*\(([^)]*)\)\s*$")


def variants(name: str) -> list[str]:
    """Other spellings a name carries: without its parenthetical, and the parenthetical when it is a name.
    "Knowledge and Advocacy for Better Livelihoods (KABIL)" -> the long name, and "KABIL"."""
    m = _PAREN.match(name)
    if not m:
        return []
    inner = m[2].strip()
    return [m[1].strip(), *([inner] if re.search(r"[A-Za-z]{2}", inner) else [])]


def name_keys(name: str) -> set[str]:
    """The name_key of a name and of each of its variants."""
    return {name_key(n) for n in (name, *variants(name))}


def spelt_alike(names: list[str], held: dict[int, list[str]]) -> set[str]:
    """The names whose own name_key, or a variant's, is one a held entity's name or alias has."""
    keys = {name_key(n) for spellings in held.values() for n in spellings}
    return {n for n in names if name_keys(n) & keys}


# The rare-word scorer: why it is the matcher is in docs/features/2026-12-11-entity-matcher.md.
LINK_SCORE = 0.85   # links when it also leads the next entity by LINK_LEAD
LINK_LEAD = 0.08
HOLD_SCORE = 0.4    # below this a name is not worth a person's time
WEIGHTS_TTL = 600

ABBREVIATIONS = {
    "ENGG": "ENGINEERING", "ENGRS": "ENGINEERS", "CORPN": "CORPORATION", "CORP": "CORPORATION",
    "INTL": "INTERNATIONAL", "MFG": "MANUFACTURING", "INDS": "INDUSTRIES", "SVCS": "SERVICES",
    "FDN": "FOUNDATION", "MGMT": "MANAGEMENT", "CHEM": "CHEMICALS", "PHARMA": "PHARMACEUTICALS",
    "BROS": "BROTHERS", "NATL": "NATIONAL",
}  # no DEV, IND, TECH, FIN or INV: each is also a name or a word of its own
# Words that say what kind of company it is, not which one.
LEGAL_WORDS = frozenset({
    "LTD", "PVT", "LIMITED", "PRIVATE", "CO", "COMPANY", "CORPORATION", "INC", "LLP", "PLC", "THE", "AND", "OF",
})


def _split_words(name: str) -> list[str]:
    """ASCII, upper case, no leading M/S, '&' as AND, initials still apart."""
    s = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode().upper()
    s = re.sub(r"^\s*M\s*/\s*S\.?\s*", "", s).replace("&", " AND ").replace("'", "")
    s = re.sub(r"\s+", " ", re.sub(r"[^A-Z0-9 ]", " ", s))
    return s.split()


def _words(name: str) -> list[str]:
    """The split words with single-letter initials joined."""
    return re.sub(r"\b([A-Z])\s(?=[A-Z]\b)", r"\1", " ".join(_split_words(name))).split()


def name_words(name: str) -> list[str]:
    """A name as comparable words: normalised, abbreviations expanded, legal words out."""
    return [w for w in (ABBREVIATIONS.get(t, t) for t in _words(name)) if w not in LEGAL_WORDS]


SHORT_FORMS = {long: short for short, long in ABBREVIATIONS.items() if long not in LEGAL_WORDS}


def search_names(name: str) -> set[str]:
    """What a fuzzy pre-filter over filed names searches for: legal words out, since "Private Limited" alone makes
    most companies alike, each abbreviation both short and long, and initials both joined and apart, as a filing
    may spell any of them. Empty for none left."""
    forms: set[str] = set()
    for words in (_words(name), _split_words(name)):
        words = [w for w in words if ABBREVIATIONS.get(w, w) not in LEGAL_WORDS]
        forms |= {" ".join(words), " ".join(ABBREVIATIONS.get(w, w) for w in words),
                  " ".join(SHORT_FORMS.get(w, w) for w in words)}
        forms.add(" ".join(" ".join(w) if re.fullmatch(r"[A-Z]{2,3}", w) else w for w in words))
    return {f for f in forms if f}


@dataclass(frozen=True, slots=True)
class WordWeights:
    """Inverse document frequency over every funder and org spelling: a word few names carry weighs more."""

    counts: Counter
    total: int

    def __call__(self, word: str) -> float:
        return math.log((self.total + 1) / (self.counts.get(word, 0) + 1)) + 1


_weights: tuple[float, WordWeights] | None = None


async def word_weights(conn: Any) -> WordWeights:
    global _weights
    if _weights and time.monotonic() - _weights[0] < WEIGHTS_TTL:
        return _weights[1]
    rows = await (await conn.execute(
        "SELECT s FROM (SELECT name AS s FROM funders UNION ALL SELECT unnest(aliases) FROM funders "
        "UNION ALL SELECT name FROM orgs UNION ALL SELECT unnest(aliases) FROM orgs) x WHERE s IS NOT NULL"
    )).fetchall()
    counts: Counter = Counter()
    for row in rows:
        counts.update(set(name_words(row["s"])))
    _weights = (time.monotonic(), WordWeights(counts, len(rows)))
    return _weights[1]


def _same_word(a: str, b: str) -> bool:
    """Equal, or a misspelling of a long word: same first letter ('Arpan' is not 'Darpan')."""
    return a == b or (a[0] == b[0] and min(len(a), len(b)) >= 5 and fuzz.ratio(a, b) >= 88)


def name_score(a: str, b: str, weight: WordWeights, kinds_apart: str = "zero", one_word_links: bool = False) -> float:
    """0 to 1: the weighted share of each name's words the other carries, the lower of the two. Different numbers
    score 0; a foundation or trust against a name without one scores 0, or with kinds_apart="propose" stays under a link.
    A single shared distinctive word stays under a link unless one_word_links."""
    wa, wb = name_words(a), name_words(b)
    kind = {w.upper() for w in _FOUNDATION_WORDS}
    ta, tb = _types(wa), _types(wb)
    mixed = bool(kind & set(wa)) != bool(kind & set(wb)) or bool(ta and tb and not ta & tb)
    if mixed and kinds_apart == "propose":
        wa, wb = [w for w in wa if w not in kind], [w for w in wb if w not in kind]
    if not wa or not wb or re.findall(r"\d+", a) != re.findall(r"\d+", b) or (mixed and kinds_apart == "zero"):
        return 0.0

    def covered(x: list[str], y: list[str]) -> float:
        return sum(weight(w) for w in x if any(_same_word(w, v) for v in y)) / sum(weight(w) for w in x)

    score = min(covered(wa, wb), covered(wb, wa))
    # Unless the words are the same ones in order, one shared word beyond the generic ones cannot tell two bodies
    # apart ("Zenith India Foundation", "Zenith Foundation India"): a person says.
    own = {w for w in wa if w.lower() not in NOISE and any(_same_word(w, v) for v in wb)}
    lone = not one_word_links and len(own) < 2 and _singular(wa) != _singular(wb)
    return min(score, LINK_SCORE - 0.01) if mixed or lone else score


def _singular(words: list[str]) -> list[str]:
    """Generic words without a plural S: "Acme Trusts" and "Acme Trust" are the same words in order."""
    return [w[:-1] if w.endswith("S") and w[:-1].lower() in NOISE else w for w in words]


def _types(words: list[str]) -> set[str]:
    """The kind of body a name says it is: a trust and a foundation of one name are two bodies."""
    return {w.rstrip("S") for w in words if w.rstrip("S") in _TYPE_WORDS}


def non_latin(name: str) -> bool:
    """A letter outside the Latin script: the ASCII words left after dropping it say too little to link on."""
    return any(c.isalpha() and not unicodedata.name(c, "").startswith("LATIN") for c in name or "")


# A foreign company form: "Acme Inc" is not "Acme Ltd", though the shared matcher drops both words.
FOREIGN_FORMS = {"INC": "INC", "PLC": "PLC", "CORP": "CORPORATION", "CORPN": "CORPORATION", "CORPORATION": "CORPORATION",
                 "LLP": "LLP"}


def spelling(name: str) -> tuple[Any, ...] | str:
    """A name as the shared matcher compares it (Ltd/Limited, case, punctuation aside); a non-Latin one as written."""
    if non_latin(name) or not name_words(name):
        return name.casefold().strip()
    forms = sorted({FOREIGN_FORMS[w] for w in re.findall(r"[A-Z]+", name.upper()) if w in FOREIGN_FORMS})
    return (tuple(name_words(name)), tuple(forms))


def same_name(a: str, b: str) -> bool:
    """Equal, or one is the other with a trailing bracket; two different brackets ("(Pune)", "(Mumbai)") are two names,
    and a bracket's inside never counts, since it can name a parent ("Acme Foundation (Acme Ltd)")."""
    if not a.strip() or not b.strip():
        return False
    full_a, full_b = spelling(a), spelling(b)
    return full_a == full_b or any(spelling(v[0]) == other for v, other in ((variants(a), full_b), (variants(b), full_a)) if v)


def never_links(a: str, b: str) -> bool:
    """A name in another script, or of legal words alone, is only ever proposed: word scores cannot judge it."""
    return non_latin(a) or non_latin(b) or not name_words(a) or not name_words(b)


async def by_name(conn: Any, table: Literal["funders", "orgs"], name: str) -> list[dict[str, Any]]:
    """Every entity a trigram search finds for the name, best score first, scored on its best spelling."""
    weight = await word_weights(conn)
    rows = await (await conn.execute(
        f"SELECT id, name, s, similarity(s, %s) AS sim FROM (SELECT id, name, name AS s FROM {table} "
        f"UNION ALL SELECT id, name, unnest(aliases) FROM {table}) x "
        "WHERE similarity(s, %s) >= 0.2 ORDER BY sim DESC LIMIT 25", (name, name),
    )).fetchall()
    best: dict[int, dict[str, Any]] = {}
    for r in rows:
        # an org and its trust or society are proposed, never linked; a company and its foundation not even that
        score = round(name_score(name, r["s"], weight, "propose" if table == "orgs" else "zero"), 3)
        if never_links(name, r["s"]):  # trigrams only
            score = round(min(float(r["sim"]), LINK_SCORE - 0.01), 3)
        if r["id"] not in best or score > best[r["id"]]["score"]:
            best[r["id"]] = {"id": r["id"], "name": r["name"], "score": score, "raw_score": round(float(r["sim"]), 3)}
    return sorted(best.values(), key=lambda c: -c["score"])


def pick(ranked: list[dict[str, Any]], blocked: set[int] | frozenset[int] = frozenset()) -> Match:
    """Link the leader when it scores LINK_SCORE and leads by LINK_LEAD; a blocked id is only proposed."""
    held = [c for c in ranked if c["score"] >= HOLD_SCORE]
    if not held:
        return Match("none")
    first, second = held[0]["score"], (held[1]["score"] if len(held) > 1 else 0.0)
    if first >= LINK_SCORE and round(first - second, 3) >= LINK_LEAD and held[0]["id"] not in blocked:
        return Match("boilerplate", held[0]["id"], first)
    return Match("trigram", None, first, held[:3])


CROWDED = 500  # a word this many entities share cannot pick one out


async def link_names(conn: Any, held: dict[int, list[str]], names: list[str], *,
                     one_word_links: bool = False) -> dict[str, Match]:
    """Each name to the held entity it links to, scored as by_name scores one; names that only propose are left out."""
    weight = await word_weights(conn)
    index: dict[str, set[int]] = defaultdict(set)
    for eid, spellings in held.items():
        for n in spellings:
            for w in name_words(n):
                index[w].add(eid)
    out = {}
    for name in names:
        rare = sorted(set(name_words(name)), key=weight, reverse=True)[:2]
        cands = set().union(*(index[w] for w in rare if 0 < len(index.get(w, ())) <= CROWDED))
        ranked = []
        for eid in cands:
            scored = (name_score(name, n, weight, one_word_links=one_word_links) for n in held[eid])
            score = max(min(s, LINK_SCORE - 0.01) if never_links(name, n) else s for s, n in zip(scored, held[eid]))
            ranked.append({"id": eid, "score": round(score, 3)})
        m = pick(sorted(ranked, key=lambda c: -c["score"]))
        if m.resolved:
            out[name] = m
    return out


def cin_key(cin: str | None) -> tuple[str, str] | None:
    """Industry code and year of incorporation: kept when a company moves state, lists, or turns public."""
    c = normalise_cin(cin) if cin else ""
    return (c[1:6], c[8:12]) if len(c) == 21 else None


def other_company(held: str | None, cin: str | None) -> bool:
    """Another company: a different industry or year, or a different serial in the same state. A move keeps both."""
    a, b = normalise_cin(held) if held else "", normalise_cin(cin) if cin else ""
    if len(a) != 21 or len(b) != 21:
        return False
    return cin_key(a) != cin_key(b) or (a[6:8] == b[6:8] and a[15:21] != b[15:21])


def domain(url: str | None) -> str | None:
    m = re.match(r"^(?:[a-z]+://)?(?:www\.)?([^/:?#]+)", (url or "").strip().lower())
    return m[1] if m and "." in m[1] else None


_DOMAIN_SQL = r"lower(substring(website from '^(?:[A-Za-z]+://)?(?:www\.)?([^/:?#]+)'))"


async def _one(conn: Any, table: str, spelling: str) -> int | None:
    """The one row whose name or alias is this spelling; None for none or two."""
    rows = await (
        await conn.execute(
            f"SELECT id FROM {table} WHERE lower(name) = lower(%s) OR EXISTS "
            "(SELECT 1 FROM unnest(aliases) AS a WHERE lower(a) = lower(%s)) ORDER BY id LIMIT 2",
            (spelling, spelling),
        )
    ).fetchall()
    return rows[0]["id"] if len(rows) == 1 else None


async def _by_website(conn: Any, table: str, website: str | None) -> list[dict[str, Any]]:
    host = domain(website)
    if not host:
        return []
    return await (
        await conn.execute(
            f"SELECT id, name, aliases FROM {table} WHERE {_DOMAIN_SQL} = %s ORDER BY id LIMIT 2", (host,)
        )
    ).fetchall()


@dataclass(frozen=True, slots=True)
class Match:
    """One dataclass for both kinds. `entity_id` is a funders.id or an orgs.id
    depending on which resolver produced it, and the caller always knows which."""

    method: Method
    entity_id: int | None = None
    score: float | None = None
    candidates: list[dict[str, Any]] = field(default_factory=list)

    @property
    def resolved(self) -> bool:
        """A trigram hit proposes; a person accepts. Everything else resolves."""
        return self.entity_id is not None


# Words that make a name a foundation or trust rather than the company itself.
_FOUNDATION_WORDS = frozenset({
    "foundation", "foundations", "trust", "trusts", "charitable", "charities", "society",
    "sansthan", "samiti",
})
_TYPE_WORDS = frozenset({"FOUNDATION", "TRUST", "SOCIETY", "SANSTHAN", "SAMITI"})


def _is_foundation(name: str) -> bool:
    return bool(set(re.findall(r"[a-z0-9]+", name.lower())) & _FOUNDATION_WORDS)


def _same_organisation(name: str, held: str, aliases: list[str]) -> bool:
    """Same distinctive name; two foundations need a multi-token core ('Tata Trusts' is not 'Tata Foundation')."""
    def same(n: str) -> bool:
        if n.lower() == name.lower():
            return True
        if _is_foundation(name) != _is_foundation(n):
            return False
        if _is_foundation(name):
            return same_but_for_boilerplate(name, n)
        return core(name) == core(n)

    return any(same(n) for n in (held, *aliases))


# Registries that give one organisation one number. An IATI publisher can hold several org IDs, so it never splits.
ONE_NUMBER_KEYS = frozenset({"ein", "uk_charity_no", "oscr_no", "rsin"})


async def _registered_apart(conn: Any, funder_id: int, ids: dict[str, str]) -> bool:
    """The funder holds another number in a one-number registry: a different organisation with the same name, as
    three US foundations that each file as 'Gupta Family Foundation'."""
    ids = {key: value for key, value in ids.items() if key in ONE_NUMBER_KEYS}
    if not ids:
        return False
    row = await (await conn.execute("SELECT external_ids FROM funders WHERE id = %s", (funder_id,))).fetchone()
    held = (row["external_ids"] if row else None) or {}
    return any(key in held and held[key] != value for key, value in ids.items())


async def resolve_funder(
    conn: Any, name: str, cin: str | None = None, website: str | None = None,
    external_ids: dict[str, str] | None = None,
) -> Match:
    """In order: foreign registry ids, CIN, exact name, alias, the name's variants, website domain, then the name score.

    A CIN hit must also look like the same organisation: filings attach to the parent (D7), so a
    foundation's research often carries its parent's CIN. Such a hit falls through to the name steps.
    No step after the ids resolves to a funder registered under another number in the same registry: such a funder
    is only proposed, so a person decides (the Gates Foundation and its Trust file under two EINs).
    """
    ids = {key: value for key, value in (external_ids or {}).items() if value}

    async def apart(funder_id: int) -> bool:
        return await _registered_apart(conn, funder_id, ids)

    for key, value in ids.items():
        row = await (
            await conn.execute(
                "SELECT id, name, aliases FROM funders WHERE external_ids->>%s = %s", (key, value)
            )
        ).fetchone()
        if row and _same_organisation(name, row["name"], row["aliases"] or []):
            return Match("identifier", row["id"])
    if cin:
        row = await (
            await conn.execute(
                "SELECT id, name, aliases FROM funders WHERE cin = %s", (normalise_cin(cin),)
            )
        ).fetchone()
        if row and _same_organisation(name, row["name"], row["aliases"] or []):
            return Match("identifier", row["id"])

    # A name two funders share resolves neither: it falls through to trigram, which only proposes.
    rows = await (await conn.execute(
        "SELECT id FROM funders WHERE lower(name) = lower(%s) ORDER BY id LIMIT 2", (name,))).fetchall()
    free = [r["id"] for r in rows if not await apart(r["id"])]
    if len(free) == 1:
        return Match("exact", free[0])

    # One funder per spelling. Two rows sharing an alias is a case a person settles.
    rows = await (
        await conn.execute(
            "SELECT id FROM funders WHERE EXISTS "
            "(SELECT 1 FROM unnest(aliases) AS a WHERE lower(a) = lower(%s)) ORDER BY id LIMIT 2",
            (name,),
        )
    ).fetchall()
    if len(rows) == 1 and not await apart(rows[0]["id"]):
        return Match("alias", rows[0]["id"])
    for spelling in variants(name):
        if (found := await _one(conn, "funders", spelling)) is not None and not await apart(found):
            return Match("alias", found)
    # A company and its foundation can share a site, so the domain must also name the same organisation.
    hits = await _by_website(conn, "funders", website)
    if len(hits) == 1 and _same_organisation(name, hits[0]["name"], hits[0]["aliases"] or []) \
            and not await apart(hits[0]["id"]):
        return Match("website", hits[0]["id"])

    # A funder filed under a different company's CIN, or another number in a one-number registry, is only proposed.
    ranked = await by_name(conn, "funders", name)
    blocked = {c["id"] for c in ranked if await apart(c["id"])}
    if cin_key(cin) and not _is_foundation(name):  # a foundation's research often carries its parent's CIN
        rows = await (await conn.execute(
            "SELECT id, cin FROM funders WHERE id = ANY(%s) AND cin IS NOT NULL", ([c["id"] for c in ranked],))
        ).fetchall()
        blocked |= {r["id"] for r in rows if other_company(r["cin"], cin)}
    return pick(ranked, blocked)


async def resolve_org(
    conn: Any, name: str, identifiers: dict[str, str] | None = None, website: str | None = None
) -> Match:
    """Identifier, exact name, alias, the name's variants, website domain, normalised name or alias, then the name
    score.
    A spelling two organisations share resolves neither and falls through to trigram, which only proposes."""
    for id_type, id_value in (identifiers or {}).items():
        if id_type in UNMATCHABLE_ID_TYPES:
            continue
        row = await (
            await conn.execute(
                "SELECT org_id FROM org_identifiers WHERE id_type = %s AND lower(id_value) = lower(%s)",
                (id_type, id_value),
            )
        ).fetchone()
        if row:
            return Match("identifier", row["org_id"])

    rows = await (
        await conn.execute("SELECT id FROM orgs WHERE lower(name) = lower(%s) ORDER BY id LIMIT 2", (name,))
    ).fetchall()
    if len(rows) == 1:
        return Match("exact", rows[0]["id"])
    if rows:  # two orgs hold the name: they tie, so it is only proposed
        return pick(await by_name(conn, "orgs", name))

    rows = await (
        await conn.execute(
            "SELECT id FROM orgs WHERE EXISTS "
            "(SELECT 1 FROM unnest(aliases) AS a WHERE lower(a) = lower(%s)) ORDER BY id LIMIT 2",
            (name,),
        )
    ).fetchall()
    if len(rows) == 1:
        return Match("alias", rows[0]["id"])
    for spelling in variants(name):
        if (found := await _one(conn, "orgs", spelling)) is not None:
            return Match("alias", found)
    hits = await _by_website(conn, "orgs", website)
    if len(hits) == 1:
        return Match("website", hits[0]["id"])

    rows = await (
        await conn.execute(
            "SELECT id, name, aliases FROM orgs WHERE similarity(name, %s) >= %s "
            "OR EXISTS (SELECT 1 FROM unnest(aliases) AS a WHERE similarity(a, %s) >= %s)",
            (name, TRIGRAM_FLOOR, name, TRIGRAM_FLOOR),
        )
    ).fetchall()
    key = name_key(name)
    hits = [(r["id"], n) for r in rows for n in (r["name"], *(r.get("aliases") or [])) if name_key(n) == key]
    same = {i for i, _ in hits}
    if len(same) == 1 and not any(non_latin(n) for n in (name, *(n for _, n in hits))):
        return Match("alias", same.pop())
    return pick(await by_name(conn, "orgs", name), blocked=same)
