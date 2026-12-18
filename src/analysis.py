"""Beprövade analysmodeller, räknade i kod (exakt och likadant varje gång – inte av AI:n).

För varje aktie som styrelsen granskar (kandidater, bevakning, innehav):
- Piotroski F-score (0–9): blir bolagets ekonomi starkare eller svagare år mot år?
- Altman Z-score: konkursrisk. Original-Z för industri/råvaror/energi, Z'' för övriga.
  Gäller inte banker och försäkringsbolag.
- Greenblatt ("Magic Formula"): vinstavkastning EBIT/EV och avkastning på kapital EBIT/(rörelsekapital + anläggningar).
- Omvänd DCF: vilken årlig tillväxt i fritt kassaflöde (10 år) som dagens värdering kräver.
- Faktorrank: percentil mot hela universumet för värde, kvalitet, momentum och låg volatilitet.

Årsredovisningarna ändras sällan och sparas i state/analys.json (hämtas om efter 30 dagar).
Marknadsdelarna (EV, vinstavkastning, DCF, Z) räknas med dagens kurs. Inget här får stoppa ett möte.
"""
from __future__ import annotations

import json
import logging
import math
import time
from pathlib import Path

import numpy as np
import pandas as pd

log = logging.getLogger(__name__)

DISCOUNT = 0.09        # diskonteringsränta i omvänd DCF (förenkling, samma för alla)
TERMINAL_G = 0.025     # evig tillväxt efter 10 år
REFRESH_DAYS = 30
FIN_SECTORS = ("Financial Services", "Financial", "Insurance", "Banks")
MANUFACTURING = ("Industrials", "Basic Materials", "Energy", "Consumer Cyclical")


# ---------- hjälp ----------
def _row(df: pd.DataFrame | None, names: tuple[str, ...]) -> pd.Series | None:
    if df is None or not len(df):
        return None
    for nm in names:
        if nm in df.index:
            s = pd.to_numeric(df.loc[nm], errors="coerce")
            if isinstance(s, pd.DataFrame):
                s = s.iloc[0]
            return s
    return None


def _v(s: pd.Series | None, i: int) -> float | None:
    if s is None or len(s) <= i:
        return None
    x = s.iloc[i]
    return float(x) if x is not None and np.isfinite(x) else None


def _div(a, b):
    return a / b if a is not None and b not in (None, 0) and np.isfinite(b) else None


def _r(x, n=3):
    return None if x is None or not math.isfinite(x) else round(x, n)


def _sorted(df):
    if df is None or not len(df.columns):
        return df
    return df.reindex(sorted(df.columns, reverse=True), axis=1)   # nyaste året först


# ---------- 1) ur årsredovisningarna (cachas) ----------
def statement_facts(inc: pd.DataFrame, bal: pd.DataFrame, cf: pd.DataFrame, info: dict) -> dict:
    """Allt som inte beror på dagens kurs. Kolumn 0 = senaste räkenskapsår."""
    inc, bal, cf = _sorted(inc), _sorted(bal), _sorted(cf)
    R = lambda df, *n: _row(df, n)  # noqa: E731
    rev = R(inc, "Total Revenue", "Operating Revenue")
    gp = R(inc, "Gross Profit")
    ebit = R(inc, "EBIT", "Operating Income")
    ni = R(inc, "Net Income", "Net Income Common Stockholders")
    ta = R(bal, "Total Assets")
    ca = R(bal, "Current Assets")
    cl = R(bal, "Current Liabilities")
    ltd = R(bal, "Long Term Debt", "Long Term Debt And Capital Lease Obligation")
    tl = R(bal, "Total Liabilities Net Minority Interest", "Total Liabilities")
    re_ = R(bal, "Retained Earnings")
    eq = R(bal, "Stockholders Equity", "Common Stock Equity")
    ppe = R(bal, "Net PPE")
    shares = R(bal, "Ordinary Shares Number", "Share Issued")
    debt = R(bal, "Total Debt")
    cash = R(bal, "Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments")
    cfo = R(cf, "Operating Cash Flow")
    fcf = R(cf, "Free Cash Flow")

    out: dict = {"räkenskapsår": str(inc.columns[0])[:10] if inc is not None and len(inc.columns) else None,
                 "sektor": info.get("sector"), "valuta": info.get("currency"),
                 "redovisningsvaluta": info.get("financialCurrency") or info.get("currency")}
    fin = str(info.get("sector") or "") in FIN_SECTORS

    # Piotroski: 9 test, räknas bara de som har data
    tests = {}
    roa0, roa1 = _div(_v(ni, 0), _v(ta, 0)), _div(_v(ni, 1), _v(ta, 1))
    if roa0 is not None:
        tests["lönsam (ROA > 0)"] = roa0 > 0
    if _v(cfo, 0) is not None:
        tests["positivt kassaflöde från rörelsen"] = _v(cfo, 0) > 0
    if roa0 is not None and roa1 is not None:
        tests["ROA ökar"] = roa0 > roa1
    if _v(cfo, 0) is not None and _v(ni, 0) is not None:
        tests["kassaflöde > vinst (vinstkvalitet)"] = _v(cfo, 0) > _v(ni, 0)
    lev0, lev1 = _div(_v(ltd, 0), _v(ta, 0)), _div(_v(ltd, 1), _v(ta, 1))
    if lev0 is not None and lev1 is not None:
        tests["lägre skuldsättning"] = lev0 <= lev1
    cr0, cr1 = _div(_v(ca, 0), _v(cl, 0)), _div(_v(ca, 1), _v(cl, 1))
    if cr0 is not None and cr1 is not None:
        tests["bättre likviditet"] = cr0 > cr1
    if _v(shares, 0) is not None and _v(shares, 1) is not None:
        tests["inga nya aktier"] = _v(shares, 0) <= _v(shares, 1) * 1.005
    gm0, gm1 = _div(_v(gp, 0), _v(rev, 0)), _div(_v(gp, 1), _v(rev, 1))
    if gm0 is not None and gm1 is not None:
        tests["bruttomarginal ökar"] = gm0 > gm1
    at0, at1 = _div(_v(rev, 0), _v(ta, 0)), _div(_v(rev, 1), _v(ta, 1))
    if at0 is not None and at1 is not None:
        tests["kapitalet används effektivare"] = at0 > at1
    if len(tests) >= 6:
        out["piotroski"] = {"poäng": sum(tests.values()), "av": len(tests),
                            "misslyckade": [k for k, ok in tests.items() if not ok]}

    # Altman (marknadsdelen räknas senare)
    if not fin and _v(ta, 0):
        t = _v(ta, 0)
        wc = (_v(ca, 0) - _v(cl, 0)) if _v(ca, 0) is not None and _v(cl, 0) is not None else None
        out["altman_in"] = {"wc_ta": _div(wc, t), "re_ta": _div(_v(re_, 0), t), "ebit_ta": _div(_v(ebit, 0), t),
                            "sales_ta": _div(_v(rev, 0), t), "eq_tl": _div(_v(eq, 0), _v(tl, 0)),
                            "tl": _v(tl, 0), "manufacturing": str(info.get("sector") or "") in MANUFACTURING}

    # Greenblatt: avkastning på kapital
    if not fin and _v(ebit, 0) is not None:
        nwc = (_v(ca, 0) - _v(cl, 0)) if _v(ca, 0) is not None and _v(cl, 0) is not None else None
        ic = (max(nwc, 0) + _v(ppe, 0)) if nwc is not None and _v(ppe, 0) is not None else None
        out["ebit"] = _v(ebit, 0)
        if ic and ic > 0:
            out["roc"] = _r(_v(ebit, 0) / ic)

    # för EV och DCF
    out["nettoskuld"] = (_v(debt, 0) or 0) - (_v(cash, 0) or 0) if _v(debt, 0) is not None or _v(cash, 0) is not None else None
    out["aktier"] = _v(shares, 0) or info.get("sharesOutstanding")
    f = [x for x in (_v(fcf, i) for i in range(3)) if x is not None]
    out["fcf_snitt"] = sum(f) / len(f) if f else None
    revs = [x for x in (_v(rev, i) for i in range(4)) if x]
    if len(revs) >= 2 and revs[-1] > 0 and revs[0] > 0:
        out["omsättning_cagr"] = _r((revs[0] / revs[-1]) ** (1 / (len(revs) - 1)) - 1)
    return out


def fetch_facts(ticker: str) -> dict | None:
    import yfinance as yf

    tk = yf.Ticker(ticker)
    info = tk.info or {}
    if str(info.get("quoteType") or "").upper() != "EQUITY":
        return None
    return statement_facts(tk.income_stmt, tk.balance_sheet, tk.cashflow, info)


# ---------- 2) med dagens kurs ----------
def implied_growth(ev: float, fcf: float, r: float = DISCOUNT, gt: float = TERMINAL_G) -> float | None:
    """Årlig FCF-tillväxt i 10 år som gör att nuvärdet = EV (sedan evig tillväxt gt)."""
    if not ev or not fcf or fcf <= 0 or ev <= 0:
        return None

    def pv(g):
        v, f = 0.0, fcf
        for t in range(1, 11):
            f *= 1 + g
            v += f / (1 + r) ** t
        return v + f * (1 + gt) / (r - gt) / (1 + r) ** 10

    lo, hi = -0.5, 1.0
    if pv(lo) > ev:
        return lo
    if pv(hi) < ev:
        return hi
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if pv(mid) < ev else (lo, mid)
    return (lo + hi) / 2


def evaluate(facts: dict, price: float | None) -> dict:
    """Färdiga poäng + korta tolkningar till styrelsen."""
    out: dict = {}
    if facts.get("räkenskapsår"):
        out["räkenskapsår"] = facts["räkenskapsår"]
    pi = facts.get("piotroski")
    if pi:
        share = pi["poäng"] / pi["av"]
        out["piotroski_f"] = {"poäng": f"{pi['poäng']}/{pi['av']}",
                              "tolkning": "stark" if share >= 0.75 else "medel" if share >= 0.5 else "svag",
                              "brister": pi["misslyckade"]}
    same_cur = facts.get("valuta") == facts.get("redovisningsvaluta")
    mcap = price * facts["aktier"] if price and facts.get("aktier") and same_cur else None
    ev = mcap + facts["nettoskuld"] if mcap and facts.get("nettoskuld") is not None else mcap
    a = facts.get("altman_in")
    if a:
        if a["manufacturing"] and mcap and a.get("tl") and None not in (a["wc_ta"], a["re_ta"], a["ebit_ta"], a["sales_ta"]):
            z = 1.2 * a["wc_ta"] + 1.4 * a["re_ta"] + 3.3 * a["ebit_ta"] + 0.6 * mcap / a["tl"] + 1.0 * a["sales_ta"]
            out["altman_z"] = {"z": _r(z, 2), "modell": "original (industri)",
                               "zon": "säker" if z > 2.99 else "gråzon" if z >= 1.81 else "risk"}
        elif None not in (a["wc_ta"], a["re_ta"], a["ebit_ta"], a["eq_tl"]):
            z = 6.56 * a["wc_ta"] + 3.26 * a["re_ta"] + 6.72 * a["ebit_ta"] + 1.05 * a["eq_tl"]
            out["altman_z"] = {"z": _r(z, 2), "modell": "Z'' (icke-tillverkande)",
                               "zon": "säker" if z > 2.6 else "gråzon" if z >= 1.1 else "risk"}
    elif str(facts.get("sektor") or "") in FIN_SECTORS:
        out["obs"] = "Finansbolag: Altman Z och avkastning på kapital gäller inte."
    g = {}
    if ev and facts.get("ebit") is not None:
        g["vinstavkastning_ebit_ev"] = _r(facts["ebit"] / ev)
    if facts.get("roc") is not None:
        g["avkastning_på_kapital"] = facts["roc"]
    if g:
        ey, roc = g.get("vinstavkastning_ebit_ev"), g.get("avkastning_på_kapital")
        g["tolkning"] = ("billigt och lönsamt" if (ey or 0) >= 0.08 and (roc or 0) >= 0.25 else
                         "lönsamt men inte billigt" if (roc or 0) >= 0.25 else
                         "billigt men låg kapitalavkastning" if (ey or 0) >= 0.08 else "varken billigt eller särskilt lönsamt")
        out["greenblatt"] = g
    if ev and facts.get("fcf_snitt"):
        ig = implied_growth(ev, facts["fcf_snitt"])
        if ig is not None:
            hist = facts.get("omsättning_cagr")
            out["omvänd_dcf"] = {
                "kräver_fcf_tillväxt_per_år_10_år": _r(ig),
                "historisk_omsättningstillväxt_per_år": hist,
                "antaganden": f"diskonteringsränta {DISCOUNT:.0%}, därefter {TERMINAL_G:.1%} evig tillväxt, FCF = snitt senaste åren",
                "tolkning": ("kursen kräver mer än bolaget vuxit" if hist is not None and ig > hist + 0.05 else
                             "kursen kräver ungefär historisk takt" if hist is not None and ig > hist - 0.05 else
                             "kursen kräver mindre än historisk takt" if hist is not None else None),
            }
    elif facts.get("fcf_snitt") is not None and facts["fcf_snitt"] <= 0:
        out["omvänd_dcf"] = {"obs": "negativt fritt kassaflöde – går inte att räkna"}
    if not same_cur:
        out["obs_valuta"] = "Kurs och redovisning i olika valutor – EV, vinstavkastning och DCF räknas inte."
    return out


# ---------- 3) faktorrank mot hela universumet ----------
def factor_ranks(m: pd.DataFrame, fund: pd.DataFrame, tickers: list[str]) -> dict:
    """Percentil 0–100 (100 = bäst) bland universumets aktier med data."""
    df = pd.DataFrame(index=m.index)
    pe = fund["pe_f"].where(fund["pe_f"] > 0) if "pe_f" in fund else None
    pe = pe.fillna(fund["pe"].where(fund["pe"] > 0)) if pe is not None and "pe" in fund else pe
    if pe is not None:
        df["värde"] = (1 / pe).reindex(df.index)
    q = [fund[c].reindex(df.index).rank(pct=True) for c in ("roe", "gm") if c in fund]
    if q:
        df["kvalitet"] = pd.concat(q, axis=1).mean(axis=1, skipna=True)
    if "mom_12_1" in m:
        df["momentum"] = m["mom_12_1"]
    if "vol_ann" in m:
        df["låg_volatilitet"] = -m["vol_ann"]
    stocks = [t for t in df.index if t in fund.index]
    ranks = df.loc[stocks].rank(pct=True) * 100 if stocks else df.iloc[0:0]
    out = {}
    for t in tickers:
        if t in ranks.index:
            row = {k: int(round(v)) for k, v in ranks.loc[t].items() if pd.notna(v)}
            if row:
                row["av_antal_aktier"] = len(stocks)
                out[t] = row
    return out


# ---------- huvudfunktion ----------
def run(tickers: list[str], md, m: pd.DataFrame, fund: pd.DataFrame, cache_path: Path, today: str,
        offline: bool = False, time_budget_s: int = 240) -> dict:
    """Returnerar {ticker: analysmodeller}. Fel i en aktie påverkar inte de andra – eller mötet."""
    cache = {}
    try:
        cache = json.loads(cache_path.read_text()) if cache_path.exists() else {}
    except Exception:  # noqa: BLE001
        cache = {}
    stale = [t for t in tickers if not offline and
             (t not in cache or (pd.Timestamp(today) - pd.Timestamp(cache[t].get("hämtad", "2000-01-01"))).days > REFRESH_DAYS)]
    t0 = time.time()
    if stale:
        from concurrent.futures import ThreadPoolExecutor

        def get(t):
            if time.time() - t0 > time_budget_s:
                return t, "tid"
            try:
                return t, fetch_facts(t)
            except Exception as e:  # noqa: BLE001
                log.debug("Analysmodeller: %s gick inte att hämta (%s)", t, e)
                return t, "fel"

        with ThreadPoolExecutor(max_workers=3) as pool:
            for t, f in pool.map(get, stale):
                if f == "tid" or f == "fel":
                    continue
                cache[t] = {"hämtad": today, "fakta": f}     # f=None: inte en aktie (fond m.m.)
        try:
            cache_path.write_text(json.dumps(cache, ensure_ascii=False, default=str))
        except Exception:  # noqa: BLE001
            pass
    ranks = factor_ranks(m, fund, tickers) if len(m) else {}
    out = {}
    for t in tickers:
        res = {}
        facts = (cache.get(t) or {}).get("fakta")
        if facts:
            try:
                res = evaluate(facts, md.last_price(t))
            except Exception as e:  # noqa: BLE001
                log.debug("Analysmodeller: %s kunde inte räknas (%s)", t, e)
        if t in ranks:
            res["faktorrank_percentil"] = ranks[t]
        if res:
            out[t] = res
        elif offline:
            out[t] = {"saknas": "analysmodeller (testläge utan internet)"}
    n = sum(1 for v in out.values() if "piotroski_f" in v or "altman_z" in v)
    log.info("Analysmodeller: %d av %d med årsredovisning, %d med faktorrank (%.0f s)",
             n, len(tickers), len(ranks), time.time() - t0)
    return out


def snapshot(res: dict | None) -> dict | None:
    """Kort sammanfattning av poängen vid beslutet – sparas på affären så att facit kan pröva modellerna."""
    if not res:
        return None
    out = {}
    if res.get("piotroski_f"):
        out["f"] = res["piotroski_f"]["poäng"]
        out["f_nivå"] = res["piotroski_f"]["tolkning"]
    if res.get("altman_z"):
        out["z_zon"] = res["altman_z"]["zon"]
    g = res.get("greenblatt") or {}
    if g.get("vinstavkastning_ebit_ev") is not None:
        out["ey"] = g["vinstavkastning_ebit_ev"]
    if g.get("avkastning_på_kapital") is not None:
        out["roc"] = g["avkastning_på_kapital"]
    d = res.get("omvänd_dcf") or {}
    if d.get("kräver_fcf_tillväxt_per_år_10_år") is not None:
        out["dcf_krav"] = d["kräver_fcf_tillväxt_per_år_10_år"]
    fr = res.get("faktorrank_percentil") or {}
    for k in ("värde", "kvalitet", "momentum"):
        if fr.get(k) is not None:
            out[f"rank_{k}"] = fr[k]
    return out or None
