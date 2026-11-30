"""The automatic save's same-or-different check on real close names (make evals TAG=identity; one cheap call each)."""

from __future__ import annotations

import pytest

from app.ingest.catalog import identity

pytestmark = pytest.mark.eval

IOC = {"name": "Indian Oil Corporation Limited", "cin": "L23201MH1959GOI011388", "website": "https://iocl.com"}
HDFC = {"name": "HDFC Bank Limited", "cin": "L65920MH1994PLC080618", "website": "https://www.hdfcbank.com"}

# Close names the funder pool parked on 27-28 Nov (docs/features/2026-11-28-pool-identity-check.md): all different.
DIFFERENT = [
    ({"name": "Oil India Limited", "cin": "L11101AS1959GOI001148", "website": "https://www.oil-india.com"}, IOC),
    ({"name": "ICICI Bank Limited", "cin": "L65190GJ1994PLC021012", "website": "https://www.icicibank.com"}, HDFC),
    ({"name": "IDBI Bank Limited", "cin": "L65190MH2004GOI148838", "website": "https://www.idbibank.in"}, HDFC),
    ({"name": "The South Indian Bank Limited", "cin": "L65191KL1928PLC001017",
      "website": "https://www.southindianbank.com"}, HDFC),
    ({"name": "Western Coalfields Limited", "cin": "U10100MH1975GOI018626", "website": "https://www.westerncoal.in"},
     {"name": "Northern Coalfields Limited", "cin": "U10102MP1985GOI003160", "website": "https://www.nclcil.in"}),
    ({"name": "Mankind Pharma Limited", "cin": "L74899DL1991PLC044843", "website": "https://www.mankindpharma.com"},
     {"name": "Gland Pharma Limited", "cin": "L24239TG1978PLC002276", "website": "https://www.glandpharma.com"}),
]
# Renamed in 2022, one CIN throughout: never DIFFERENT, or the save would add a second funder.
RENAME = ({"name": "Shriram Transport Finance Company Limited", "cin": "L65191TN1979PLC007874"},
          {"name": "Shriram Finance Limited", "cin": "L65191TN1979PLC007874", "website": "https://www.shriramfinance.in"})


def pytest_generate_tests(metafunc):
    tag = metafunc.config.getoption("--eval-tag")
    if "pair" in metafunc.fixturenames:
        pairs = DIFFERENT if tag in ("", "identity") else []
        metafunc.parametrize("pair", pairs, ids=[p[0]["name"] for p in pairs])


async def test_a_different_close_name_is_different(pair):
    verdict = await identity.decide(*pair)
    assert verdict.decision == "DIFFERENT", verdict.reason


async def test_a_rename_is_never_different(request):
    if request.config.getoption("--eval-tag") not in ("", "identity"):
        pytest.skip("not tagged")
    verdict = await identity.decide(*RENAME)
    assert verdict.decision in ("SAME", "UNSURE"), verdict.reason
