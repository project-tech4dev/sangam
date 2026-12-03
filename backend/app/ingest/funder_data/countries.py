"""ISO 3166 country codes for the IRS e-file's own codes (FIPS 10-4 based): its IS is Israel, not Iceland."""

from __future__ import annotations

# 'XX' when the filing names no country, or one ISO has no code for (OC, "other country").
UNKNOWN = "XX"

IRS_TO_ISO = {
    "AA": "AW", "AC": "AG", "AE": "AE", "AF": "AF", "AG": "DZ", "AJ": "AZ", "AL": "AL", "AM": "AM", "AN": "AD",
    "AO": "AO", "AQ": "AS", "AR": "AR", "AS": "AU", "AU": "AT", "AV": "AI", "BA": "BH", "BB": "BB", "BC": "BW",
    "BD": "BM", "BE": "BE", "BF": "BS", "BG": "BD", "BH": "BZ", "BK": "BA", "BL": "BO", "BM": "MM", "BN": "BJ",
    "BO": "BY", "BP": "SB", "BR": "BR", "BT": "BT", "BU": "BG", "BX": "BN", "BY": "BI", "CA": "CA", "CB": "KH",
    "CD": "TD", "CE": "LK", "CF": "CG", "CG": "CD", "CH": "CN", "CI": "CL", "CJ": "KY", "CM": "CM", "CN": "KM",
    "CO": "CO", "CQ": "MP", "CS": "CR", "CT": "CF", "CU": "CU", "CV": "CV", "CY": "CY", "DA": "DK", "DJ": "DJ",
    "DO": "DM", "DR": "DO", "EC": "EC", "EG": "EG", "EI": "IE", "EK": "GQ", "EN": "EE", "ER": "ER", "ES": "SV",
    "ET": "ET", "EZ": "CZ", "FI": "FI", "FJ": "FJ", "FK": "FK", "FM": "FM", "FO": "FO", "FP": "PF", "FR": "FR",
    "GA": "GM", "GG": "GE", "GH": "GH", "GI": "GI", "GJ": "GD", "GK": "GG", "GL": "GL", "GM": "DE", "GQ": "GU",
    "GR": "GR", "GT": "GT", "GV": "GN", "GY": "GY", "GZ": "PS", "HA": "HT", "HK": "HK", "HO": "HN", "HR": "HR",
    "HU": "HU", "IC": "IS", "ID": "ID", "IM": "IM", "IN": "IN", "IR": "IR", "IS": "IL", "IT": "IT", "IV": "CI",
    "IZ": "IQ", "JA": "JP", "JE": "JE", "JM": "JM", "JO": "JO", "JQ": "UM", "KE": "KE", "KG": "KG", "KN": "KP",
    "KR": "KI", "KS": "KR", "KU": "KW", "KV": "XK", "KZ": "KZ", "LA": "LA", "LE": "LB", "LG": "LV", "LH": "LT",
    "LI": "LR", "LO": "SK", "LS": "LI", "LT": "LS", "LU": "LU", "LY": "LY", "MA": "MG", "MC": "MO", "MD": "MD",
    "MG": "MN", "MH": "MS", "MI": "MW", "MJ": "ME", "MK": "MK", "ML": "ML", "MN": "MC", "MO": "MA", "MP": "MU",
    "MR": "MR", "MT": "MT", "MU": "OM", "MV": "MV", "MX": "MX", "MY": "MY", "MZ": "MZ", "NC": "NC", "NE": "NU",
    "NG": "NE", "NH": "VU", "NI": "NG", "NL": "NL", "NO": "NO", "NP": "NP", "NR": "NR", "NS": "SR", "NU": "NI",
    "NZ": "NZ", "OD": "SS", "PA": "PY", "PC": "PN", "PE": "PE", "PK": "PK", "PL": "PL", "PM": "PA", "PO": "PT",
    "PP": "PG", "PS": "PW", "PU": "GW", "QA": "QA", "RI": "RS", "RM": "MH", "RO": "RO", "RP": "PH", "RQ": "PR",
    "RS": "RU", "RW": "RW", "SA": "SA", "SC": "KN", "SE": "SC", "SF": "ZA", "SG": "SN", "SI": "SI", "SL": "SL",
    "SM": "SM", "SN": "SG", "SO": "SO", "SP": "ES", "ST": "LC", "SU": "SD", "SW": "SE", "SY": "SY", "SZ": "CH",
    "TB": "BL", "TD": "TT", "TH": "TH", "TI": "TJ", "TK": "TC", "TN": "TO", "TO": "TG", "TP": "ST", "TS": "TN",
    "TT": "TL", "TU": "TR", "TV": "TV", "TW": "TW", "TX": "TM", "TZ": "TZ", "UC": "CW", "UG": "UG", "UK": "GB",
    "UP": "UA", "US": "US", "UV": "BF", "UY": "UY", "UZ": "UZ", "VC": "VC", "VE": "VE", "VI": "VG", "VM": "VN",
    "VQ": "VI", "VT": "VA", "WA": "NA", "WE": "PS", "WI": "EH", "WS": "WS", "WZ": "SZ", "YM": "YE", "ZA": "ZM",
    "ZI": "ZW",
}


def iso_country(code: str, city: str = "") -> str:
    """The ISO code for an IRS country code. GB is Gabon to the IRS, but filers mostly mean Britain by it: London,
    Glasgow; only a grant to Libreville is read as Gabon."""
    code = code.strip().upper()
    if code == "GB":
        return "GA" if city.strip().upper() == "LIBREVILLE" else "GB"
    return IRS_TO_ISO.get(code, UNKNOWN)
