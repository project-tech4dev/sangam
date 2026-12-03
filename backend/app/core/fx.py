"""Foreign amounts as INR, at a fixed yearly rate, so a dollar figure is never stored as rupees."""

from __future__ import annotations

import re

from app.core.fx_ecb import PER_EUR

SOURCE = "RBI Handbook of Statistics on the Indian Economy 2026, Table 133 (financial-year annual averages)"
SOURCE_URL = "https://www.rbi.org.in/Scripts/PublicationsView.aspx?id=23958"
RBI_CURRENCIES = ("USD", "GBP", "EUR", "JPY")
# Every other currency ECB quotes converts through the euro: RBI's INR per EUR / ECB's units per EUR (fx_ecb.py).
CURRENCIES = (*RBI_CURRENCIES, *sorted(PER_EUR))

# Rupees per unit (JPY per 100 yen, as RBI prints it), FBIL reference rates since July 2018.
_TABLE: dict[str, tuple[float, float, float, float]] = {
    "FY2015-16": (65.4685, 98.7260, 72.2894, 54.5934),
    "FY2016-17": (67.0720, 87.6897, 73.6087, 62.0350),
    "FY2017-18": (64.4549, 85.5129, 75.4378, 58.1822),
    "FY2018-19": (69.9229, 91.7865, 80.9580, 63.0468),
    "FY2019-20": (70.8970, 90.1587, 78.7997, 65.2442),
    "FY2020-21": (74.2250, 97.0386, 86.5835, 70.0366),
    "FY2021-22": (74.5039, 101.8107, 86.5922, 66.3389),
    "FY2022-23": (80.3635, 96.8216, 83.6826, 59.4073),
    "FY2023-24": (82.7897, 104.0468, 89.8022, 57.3740),
    "FY2024-25": (84.5756, 107.8792, 90.7604, 55.5302),
    "FY2025-26": (88.3071, 118.4359, 102.4625, 58.6542),
}
_PER = {"USD": 1, "GBP": 1, "EUR": 1, "JPY": 100}

# Marked, so an Indian report's bare "2024" is still refused rather than guessed.
CALENDAR_YEAR = re.compile(r"^(?:CY|TY)(\d{4})$")


def rate(currency: str, fiscal_year: str) -> float | None:
    """Rupees for one unit of the currency over that Indian fiscal year; None when the table has no figure."""
    row = _TABLE.get(fiscal_year)
    if row is None:
        return None
    if currency in _PER:
        return row[RBI_CURRENCIES.index(currency)] / _PER[currency]
    per_eur = PER_EUR.get(currency, {}).get(fiscal_year)
    return row[RBI_CURRENCIES.index("EUR")] / per_eur if per_eur else None


def inr_for(value: float, currency: str, fiscal_year: str | None) -> tuple[float, str] | None:
    """The INR figure and a note naming the rate, or None so the caller holds the amount rather than guess."""
    if currency == "INR":
        return round(value, 2), ""
    r = rate(currency, fiscal_year) if fiscal_year else None
    if r is None:
        return None
    if currency in _PER:
        return round(value * r, 2), f"{currency} at {r:.4f}, RBI {fiscal_year} average"
    return round(value * r, 2), f"{currency} at {r:.6g}, RBI {fiscal_year} EUR average / ECB {currency} per EUR"


def fiscal_year_for(period: str) -> str | None:
    """A calendar or tax year (CY2024, TY2024) as Sangam's FY2024-25, #492's rule; None for anything else."""
    m = CALENDAR_YEAR.match(period.strip().upper())
    if not m:
        return None
    y = int(m.group(1))
    return f"FY{y}-{(y + 1) % 100:02d}"
