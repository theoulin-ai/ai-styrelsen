"""Vilka instrument styrelsen får välja bland.

USA-listorna (S&P 500 + Nasdaq-100) hämtas från Wikipedia vid varje körning så att
de hålls aktuella. Går det inte används en reservlista. Stockholm och energi/ETF:er
är fasta listor här nedan – lägg till eller ta bort fritt.
"""
from __future__ import annotations

import io
import logging

import pandas as pd
import requests

log = logging.getLogger(__name__)

# Stockholmsbörsen, i huvudsak Large Cap (Yahoo-tickers). Felaktiga/avnoterade
# tickers hoppas över automatiskt.
SWEDEN = [
    "AAK.ST", "ABB.ST", "ADDT-B.ST", "AFRY.ST", "ALFA.ST", "ALIV-SDB.ST", "ASSA-B.ST",
    "ATCO-A.ST", "ATCO-B.ST", "AXFO.ST", "AZN.ST", "BALD-B.ST", "BEIJ-B.ST", "BILL.ST",
    "BOL.ST", "CAST.ST", "ELUX-B.ST", "EPI-A.ST", "EQT.ST", "ERIC-B.ST", "ESSITY-B.ST",
    "EVO.ST", "FABG.ST", "GETI-B.ST", "HEXA-B.ST", "HM-B.ST", "HOLM-B.ST", "HUFV-A.ST",
    "HUSQ-B.ST", "INDT.ST", "INDU-C.ST", "INVE-B.ST", "KINV-B.ST", "LATO-B.ST",
    "LIFCO-B.ST", "LUND-B.ST", "MTRS.ST", "MYCR.ST", "NCC-B.ST", "NDA-SE.ST", "NIBE-B.ST",
    "NOLA-B.ST", "PEAB-B.ST", "SAAB-B.ST", "SAGA-B.ST", "SAND.ST", "SCA-B.ST", "SEB-A.ST",
    "SECU-B.ST", "SECT-B.ST", "SHB-A.ST", "SINCH.ST", "SKA-B.ST", "SKF-B.ST", "SOBI.ST",
    "SSAB-A.ST", "SWEC-B.ST", "SWED-A.ST", "TEL2-B.ST", "TELIA.ST", "THULE.ST",
    "TREL-B.ST", "VITR.ST", "VOLCAR-B.ST", "VOLV-B.ST", "WALL-B.ST",
]

# Energi, råvaror och breda fonder (ETF:er handlas som vanliga aktier).
ENERGY_AND_BROAD = [
    # energi & råvaror
    "XLE", "XOP", "USO", "BNO", "UNG", "ICLN", "TAN", "URA", "EQNR", "GLD", "SLV", "CPER",
    # breda index & räntor
    "SPY", "QQQ", "VT", "ACWI", "EFA", "EEM", "VGK", "TLT", "IEF",
    # sektorer
    "XLK", "XLF", "XLV", "XLI", "XLU", "SMH",
]

US_FALLBACK = [
    "AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "AVGO", "BRK-B", "JPM",
    "V", "MA", "UNH", "XOM", "CVX", "LLY", "JNJ", "PG", "HD", "COST", "NFLX", "AMD",
    "ORCL", "CRM", "ADBE", "PEP", "KO", "WMT", "BAC", "ASML", "INTC", "QCOM", "TXN",
    "CAT", "GE", "NEE", "COP", "SLB", "LIN", "MRK",
]

_UA = {"User-Agent": "Mozilla/5.0 (ai-styrelsen research bot)"}


def _wiki_tickers(url: str, column_candidates: tuple[str, ...]) -> list[str]:
    html = requests.get(url, headers=_UA, timeout=30).text
    for table in pd.read_html(io.StringIO(html)):
        for col in column_candidates:
            if col in table.columns:
                vals = table[col].dropna().astype(str).str.strip()
                vals = vals[vals.str.fullmatch(r"[A-Z][A-Z.\-]{0,6}")]
                if len(vals) > 50:
                    return [v.replace(".", "-") for v in vals]  # BRK.B -> BRK-B (Yahoo)
    raise ValueError(f"hittade ingen tickerkolumn på {url}")


def us_tickers() -> list[str]:
    out: list[str] = []
    for url in (
        "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies",
        "https://en.wikipedia.org/wiki/Nasdaq-100",
    ):
        try:
            out += _wiki_tickers(url, ("Symbol", "Ticker"))
        except Exception as e:  # noqa: BLE001
            log.warning("Kunde inte hämta %s (%s) – använder reservlista", url, e)
    if not out:
        out = US_FALLBACK
    return sorted(set(out))


def build_universe() -> dict[str, str]:
    """ticker -> region ('SE', 'US', 'ETF')"""
    uni: dict[str, str] = {}
    for t in us_tickers():
        uni[t] = "US"
    for t in ENERGY_AND_BROAD:
        uni[t] = "ETF"
    for t in SWEDEN:
        uni[t] = "SE"
    return uni


def currency_of(ticker: str) -> str:
    return "SEK" if ticker.endswith(".ST") else "USD"
