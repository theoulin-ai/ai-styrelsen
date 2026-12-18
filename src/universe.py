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

# Stockholmsbörsen Mid Cap och växande bolag – här finns morgondagens större bolag.
# Felaktiga tickers hoppas över automatiskt (de får ingen kursdata).
SWEDEN_MID = [
    "AAK.ST", "ACAD.ST", "ALIF-B.ST", "ALLEI.ST", "AMBEA.ST", "AQ.ST", "ARJO-B.ST",
    "ATRLJ-B.ST", "ATT.ST", "AZA.ST", "BEIA-B.ST", "BETS-B.ST", "BHG.ST", "BICO.ST", "BIOA-B.ST",
    "BIOG-B.ST", "BONAV-B.ST", "BOOZT.ST", "BRAV.ST", "BUFAB.ST", "BURE.ST", "CAMX.ST", "CATE.ST",
    "CIBUS.ST", "CLAS-B.ST", "COOR.ST", "CORE-B.ST", "DIOS.ST", "DOM.ST", "DUNI.ST",
    "ELAN-B.ST", "EMBRAC-B.ST", "ENEA.ST", "EPRO-B.ST", "GRNG.ST", "HEBA-B.ST", "HMS.ST",
    "HPOL-B.ST", "HTRO.ST", "INSTAL.ST", "INWI.ST", "ITAB.ST", "JM.ST", "KAR.ST",
    "KFAST-B.ST", "KNOW.ST", "LAGR-B.ST", "LIAB.ST", "LIME.ST", "LOOMIS.ST", "MCOV-B.ST",
    "MEKO.ST", "MIPS.ST", "MTG-B.ST", "NCAB.ST", "NETI-B.ST",
    "NOBI.ST", "NOTE.ST", "NP3.ST", "OEM-B.ST", "PDX.ST", "PLAZ-B.ST", "PNDX-B.ST",
    "PRIC-B.ST", "RATO-B.ST", "SAVE.ST", "SBB-B.ST", "SDIP-B.ST", "SIVE.ST",
    "SKIS-B.ST", "SLP-B.ST", "STOR-B.ST", "SYNSAM.ST", "SYSR.ST", "TOBII.ST", "TROAX.ST",
    "VBG-B.ST", "VIMIAN.ST", "VNV.ST", "VPLAY-B.ST", "WIHL.ST", "XVIVO.ST", 
    "ASMDEE-B.ST", "CTM.ST", "HANZA.ST", "IMMNOV.ST", "KAMBI.ST",
    "LINC.ST", "MYCR.ST", "NEWA-B.ST", "PACT.ST", "SANION.ST", "SEZI.ST", "VOLO.ST",
]

# Breda indexfonder som ALLTID visas för styrelsen – så att den själv kan välja index
# (det den jämförs med) i stället för enskilda bolag, eller som en kärna i portföljen.
CORE_FUNDS = ["ACWI", "VT", "SPY", "QQQ", "XACT-OMXS30.ST"]

# Energi, råvaror och breda fonder (ETF:er handlas som vanliga aktier).
ENERGY_AND_BROAD = [
    # energi & råvaror
    "XLE", "XOP", "USO", "BNO", "UNG", "ICLN", "TAN", "URA", "EQNR", "GLD", "SLV", "CPER",
    # breda index & räntor
    "SPY", "QQQ", "VT", "ACWI", "EFA", "EEM", "VGK", "TLT", "IEF",
    # sektorer
    "XLK", "XLF", "XLV", "XLI", "XLU", "SMH",
    # svensk indexfond
    "XACT-OMXS30.ST",
]

# Nasdaq-100-bolag som inte ingår i S&P 500 (mest utländska). Wikipedias Nasdaq-100-tabell
# går inte att läsa automatiskt, och resten av Nasdaq-100 finns redan i S&P 500.
NASDAQ_EXTRA = ["ASML", "ARM", "AZN", "PDD", "MELI", "CCEP", "TEAM", "MRVL", "SHOP", "TRI", "GFS", "ZS",
                "MSTR", "ALAB", "BIDU", "JD", "NTES"]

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
        for c in table.columns:
            # kolumnnamn kan ha fotnoter ("Ticker[12]") eller vara i flera nivåer
            name = " ".join(map(str, c)) if isinstance(c, tuple) else str(c)
            if any(name.strip().startswith(cand) for cand in column_candidates):
                vals = table[c].dropna().astype(str).str.strip()
                vals = vals[vals.str.fullmatch(r"[A-Z][A-Z.\-]{0,6}")]
                if len(vals) > 50:
                    return [v.replace(".", "-") for v in vals]  # BRK.B -> BRK-B (Yahoo)
    raise ValueError(f"hittade ingen tickerkolumn på {url}")


def us_tickers() -> list[str]:
    out: list[str] = []
    for url in (
        "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies",
        # mellanstora och små bolag – där nästa generations vinnare brukar finnas
        "https://en.wikipedia.org/wiki/List_of_S%26P_400_companies",
        "https://en.wikipedia.org/wiki/List_of_S%26P_600_companies",
    ):
        try:
            out += _wiki_tickers(url, ("Symbol", "Ticker"))
        except Exception as e:  # noqa: BLE001
            log.warning("Kunde inte hämta %s (%s) – använder reservlista", url, e)
    if not out:
        out = US_FALLBACK
    return sorted(set(out) | set(NASDAQ_EXTRA))


# Euro-börsernas största bolag (i huvudsak Euro Stoxx 50 + några till). Screenas från steg 2.
# Felaktiga/avnoterade tickers hoppas över automatiskt (de får ingen kursdata).
EUROPE = [
    "ADS.DE", "ADYEN.AS", "AD.AS", "AI.PA", "AIR.PA", "ALV.DE", "ABI.BR", "ASML.AS", "CS.PA", "BAS.DE",
    "BAYN.DE", "BBVA.MC", "SAN.MC", "BMW.DE", "BNP.PA", "BN.PA", "DB1.DE", "DHL.DE", "DTE.DE", "ENEL.MI",
    "ENI.MI", "EL.PA", "RACE.MI", "IBE.MC", "ITX.MC", "IFX.DE", "INGA.AS", "ISP.MI", "KER.PA", "OR.PA",
    "MC.PA", "MBG.DE", "MUV2.DE", "NOKIA.HE", "PRX.AS", "RMS.PA", "SAF.PA", "SAN.PA", "SAP.DE", "SU.PA",
    "SIE.DE", "STLAM.MI", "TTE.PA", "DG.PA", "UCG.MI", "VOW3.DE", "WKL.AS", "RHM.DE", "ENR.DE", "HEI.DE",
    "MTX.DE", "SY1.DE", "ZAL.DE", "KNEBV.HE", "NESTE.HE", "SAMPO.HE", "UPM.HE", "WRT1V.HE", "CAP.PA",
    "DSY.PA", "HO.PA", "ENGI.PA", "ORA.PA", "PUB.PA", "STMPA.PA", "HEIA.AS", "PHIA.AS", "ASM.AS",
    "BESI.AS", "UMG.AS", "PRY.MI", "LDO.MI", "G.MI", "AMS.MC", "REP.MC", "KBC.BR", "UCB.BR",
    "VER.VI", "EDP.LS", "KRZ.IR",
]


def build_universe(europe: bool = False) -> dict[str, str]:
    """ticker -> region ('SE', 'US', 'EU', 'ETF'). Europa tas med först när kostnadssteget tillåter."""
    uni: dict[str, str] = {}
    if europe:
        for t in EUROPE:
            uni[t] = "EU"
    for t in us_tickers():
        uni[t] = "US"
    for t in ENERGY_AND_BROAD:
        uni[t] = "ETF"
    for t in SWEDEN + SWEDEN_MID:
        uni[t] = "SE"
    for t in ENERGY_AND_BROAD:   # svensk indexfond ska räknas som fond, inte Stockholmsaktie
        uni[t] = "ETF"
    return uni


# Euro-börser (Yahoo-suffix): Xetra/Frankfurt, Paris, Amsterdam, Milano, Madrid, Helsingfors,
# Bryssel, Wien, Lissabon, Dublin. Handlas bara via spanarens förslag (inte i screeningen).
EUR_SUFFIXES = (".DE", ".F", ".PA", ".AS", ".MI", ".MC", ".HE", ".BR", ".VI", ".LS", ".IR")
FX_TICKER = {"USD": "USDSEK=X", "EUR": "EURSEK=X"}


def currency_of(ticker: str) -> str:
    if ticker.endswith(".ST"):
        return "SEK"
    if ticker.endswith(EUR_SUFFIXES):
        return "EUR"
    return "USD"


def region_of(ticker: str) -> str:
    return {"SEK": "SE", "EUR": "EU"}.get(currency_of(ticker), "US")
