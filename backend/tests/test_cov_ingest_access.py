"""Whether Import may read a URL: the registry, robots.txt, and the banner a labelled source gets."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

import httpx
import pytest

from app.core.egress import EgressRefused
from app.ingest.reading import access
from app.ingest.reading.registry import AccessRule
from tests.cov_ingest_fakes import BrokenPool, ScriptConn, ScriptPool


def source(**over) -> SimpleNamespace:
    base = {"name": "Give.do", "host": "give.do", "access_rule": AccessRule.CRAWL_ALLOWED, "basis": "Checked by a person.",
                "path_scoped": False, "dispatchable": True, "path_refusal": lambda url: None, "key": "give_do"}
    return SimpleNamespace(**{**base, **over})


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    """No DNS, no robots cache carried between tests, and no proposals reaching a database."""
    async def public(url):
        return None

    async def noted(host, url, *, robots_result):
        noted.calls.append((host, url, robots_result))

    noted.calls = []
    monkeypatch.setattr(access, "private_address_refusal", public)
    monkeypatch.setattr(access, "_ROBOTS", {})
    monkeypatch.setattr(access, "_LOADING", {})
    monkeypatch.setattr(access, "_note_proposal", noted)
    monkeypatch.setattr(access, "rule_for_url", lambda url: None)
    serve(monkeypatch, lambda request: pytest.fail(f"network: {request.url}"))
    return noted


def robots(answer: bool | None, monkeypatch):
    async def allows(scheme, host, url):
        return answer
    monkeypatch.setattr(access, "_robots_allows", allows)


class TestCheckUrl:
    async def test_not_http_is_refused(self):
        assert "not an http(s) URL" in await access.check_url("ftp://example.org/a")

    async def test_credentials_in_the_url_are_refused(self):
        assert "user name or password" in await access.check_url("https://me:pw@example.org/")

    async def test_a_private_address_is_refused(self, monkeypatch):
        async def private(url):
            return "10.0.0.1 is private"
        monkeypatch.setattr(access, "private_address_refusal", private)
        assert await access.check_url("https://intranet.example/") == "10.0.0.1 is private"

    async def test_a_check_that_raises_is_a_reason_not_a_raise(self, monkeypatch):
        def broken(url):
            raise ValueError("bad registry")
        monkeypatch.setattr(access, "rule_for_url", broken)
        out = await access.check_url("https://example.org/")
        assert "could not be checked (ValueError: bad registry)" in out

    async def test_a_held_source_is_refused_with_its_basis(self, monkeypatch):
        held = source(dispatchable=False, access_rule=AccessRule.NO_SCRAPING, basis="Terms forbid it.")
        monkeypatch.setattr(access, "rule_for_url", lambda url: (held.access_rule, held))
        out = await access.check_url("https://give.do/x")
        assert "must not be read automatically" in out and "Terms forbid it." in out

    async def test_a_path_scoped_source_refuses_paths_it_does_not_claim(self, monkeypatch):
        scoped = source(path_scoped=True, path_refusal=lambda url: "only /discover/ is open")
        monkeypatch.setattr(access, "rule_for_url", lambda url: (scoped.access_rule, scoped))
        out = await access.check_url("https://give.do/admin")
        assert "only /discover/ is open" in out and "Report this" in out

    async def test_an_unclassified_readable_host_is_noted_as_a_proposal(self, monkeypatch, offline):
        robots(True, monkeypatch)
        assert await access.check_url("https://new.example.org/csr") is None
        assert offline.calls == [("new.example.org", "https://new.example.org/csr", "allowed")]

    async def test_robots_disallow_refuses(self, monkeypatch):
        robots(False, monkeypatch)
        assert "disallows this path" in await access.check_url("https://example.org/private")

    async def test_unreadable_robots_on_an_unknown_host_reads_and_is_noted(self, monkeypatch, offline):
        robots(None, monkeypatch)
        assert await access.check_url("https://example.org/report.pdf") is None
        assert offline.calls == [("example.org", "https://example.org/report.pdf", "unreadable")]

    async def test_unreadable_robots_on_a_checked_host_reads(self, monkeypatch):
        robots(None, monkeypatch)
        known = source()
        monkeypatch.setattr(access, "rule_for_url", lambda url: (known.access_rule, known))
        assert await access.check_url("https://give.do/") is None

    async def test_unreadable_robots_on_a_path_scoped_host_refuses(self, monkeypatch):
        robots(None, monkeypatch)
        scoped = source(path_scoped=True)
        monkeypatch.setattr(access, "rule_for_url", lambda url: (scoped.access_rule, scoped))
        assert "read only on paths robots.txt leaves open" in await access.check_url("https://give.do/discover/a")


def serve(monkeypatch, handler):
    monkeypatch.setattr(access, "guarded_client",
                        lambda **kw: httpx.AsyncClient(transport=httpx.MockTransport(handler), **kw))


class TestRobots:
    async def test_a_served_file_is_obeyed(self, monkeypatch):
        serve(monkeypatch, lambda r: httpx.Response(200, text="User-agent: *\nDisallow: /private\n"))
        assert await access._robots_allows("https", "a.org", "https://a.org/private/x") is False
        assert await access._robots_allows("https", "a.org", "https://a.org/open") is True

    async def test_an_empty_file_allows_everything(self, monkeypatch):
        serve(monkeypatch, lambda r: httpx.Response(200, text=""))
        assert await access._robots_allows("https", "b.org", "https://b.org/x") is True

    async def test_a_4xx_means_no_restrictions(self, monkeypatch):
        serve(monkeypatch, lambda r: httpx.Response(404))
        assert await access._robots_allows("https", "c.org", "https://c.org/x") is True

    async def test_a_5xx_is_unreadable(self, monkeypatch):
        serve(monkeypatch, lambda r: httpx.Response(503))
        assert await access._robots_allows("https", "d.org", "https://d.org/x") is None

    async def test_a_network_failure_is_unreadable(self, monkeypatch):
        def boom(request):
            raise httpx.ConnectError("refused")
        serve(monkeypatch, boom)
        assert await access._robots_allows("https", "e.org", "https://e.org/x") is None

    async def test_robots_is_fetched_once_per_host(self, monkeypatch):
        seen = []

        def handler(request):
            seen.append(str(request.url))
            return httpx.Response(200, text="User-agent: *\nAllow: /\n")
        serve(monkeypatch, handler)
        await access._robots_allows("https", "f.org", "https://f.org/1")
        await access._robots_allows("https", "f.org", "https://f.org/2")
        assert seen == ["https://f.org/robots.txt"]

    async def test_an_unreadable_file_is_asked_again_once_it_expires(self, monkeypatch):
        seen, clock = [], [1000.0]

        def handler(request):
            seen.append(str(request.url))
            return httpx.Response(503) if len(seen) <= 2 else httpx.Response(200, text="User-agent: *\nDisallow: /x\n")
        serve(monkeypatch, handler)
        monkeypatch.setattr(access.time, "monotonic", lambda: clock[0])
        assert await access._robots_allows("https", "g.org", "https://g.org/x") is None
        assert await access._robots_allows("https", "g.org", "https://g.org/x") is None
        clock[0] += access.UNREADABLE_RETRY_S
        assert await access._robots_allows("https", "g.org", "https://g.org/x") is False
        assert len(seen) == 3

    async def test_parallel_checks_on_one_host_fetch_once(self, monkeypatch):
        seen = []

        async def handler(request):
            seen.append(1)
            await asyncio.sleep(0.01)  # the other checks arrive while this fetch is in flight
            return httpx.Response(200, text="User-agent: *\nDisallow: /x\n")
        serve(monkeypatch, handler)
        await asyncio.gather(*(access._robots_allows("https", "i.org", f"https://i.org/{n}") for n in range(5)))
        assert len(seen) == 1

    async def test_a_refusal_that_clears_on_the_retry_is_obeyed(self, monkeypatch):
        replies = iter([EgressRefused("REFUSED: does not resolve"), httpx.Response(404)])

        def handler(request):
            reply = next(replies)
            if isinstance(reply, Exception):
                raise reply
            return reply
        serve(monkeypatch, handler)
        assert await access._robots_allows("https", "m.org", "https://m.org/x") is True

    async def test_a_redirect_to_a_private_address_closes_the_host(self, monkeypatch):
        def refused(request):
            raise EgressRefused("REFUSED: private address")
        serve(monkeypatch, refused)
        assert await access._robots_allows("https", "j.org", "https://j.org/x") is False

    async def test_a_closed_host_is_asked_again_once_it_expires(self, monkeypatch):
        clock, replies = [1000.0], iter([EgressRefused("REFUSED: does not resolve")] * 2 + [httpx.Response(404)])

        def handler(request):
            reply = next(replies)
            if isinstance(reply, Exception):
                raise reply
            return reply
        serve(monkeypatch, handler)
        monkeypatch.setattr(access.time, "monotonic", lambda: clock[0])
        assert await access._robots_allows("https", "k.org", "https://k.org/x") is False
        clock[0] += access.UNREADABLE_RETRY_S
        assert await access._robots_allows("https", "k.org", "https://k.org/x") is True

    async def test_a_failure_that_clears_on_the_retry_is_obeyed(self, monkeypatch):
        replies = iter([httpx.Response(503), httpx.Response(200, text="User-agent: *\nDisallow: /x\n")])
        serve(monkeypatch, lambda r: next(replies))
        assert await access._robots_allows("https", "h.org", "https://h.org/x") is False


class TestNoteProposal:
    async def test_the_host_is_normalised_and_upserted(self, monkeypatch):
        monkeypatch.undo()  # the autouse fixture stubbed _note_proposal itself
        pool = ScriptPool(ScriptConn())
        monkeypatch.setattr(access, "get_pool", lambda: pool)
        await access._note_proposal("WWW.Example.org", "https://www.example.org/a", robots_result="allowed")
        [(_sql, params)] = pool.conn.sql("INSERT INTO ingest_source_proposals")
        assert params == ("example.org", "https://www.example.org/a", "allowed")
        assert pool.conn.sql("lock_timeout")

    async def test_a_failure_is_swallowed(self, monkeypatch):
        monkeypatch.undo()
        monkeypatch.setattr(access, "get_pool", lambda: BrokenPool())
        assert await access._note_proposal("a.org", "https://a.org", robots_result="allowed") is None


class TestBanner:
    def test_no_source_no_banner(self):
        assert access.source_banner("https://example.org") == ""

    @pytest.mark.parametrize(("rule", "phrase"), [
        (AccessRule.MANUAL_AGGREGATOR, "is an aggregator"),
        (AccessRule.INTERNAL_RESEARCH, "the team's earlier research"),
    ])
    def test_a_labelled_source_opens_with_how_to_save_it(self, monkeypatch, rule, phrase):
        monkeypatch.setattr(access, "rule_for_url", lambda url: (rule, source(access_rule=rule)))
        assert phrase in access.source_banner("https://give.do/discover/x")

    def test_a_plain_source_has_no_banner(self, monkeypatch):
        monkeypatch.setattr(access, "rule_for_url", lambda url: (AccessRule.CRAWL_ALLOWED, source()))
        assert access.source_banner("https://give.do/") == ""

    def test_canonical_url_is_httpx_form(self):
        assert access.canonical_url("https://Example.org/a/../b") == "https://example.org/b"
