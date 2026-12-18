"""Hämtar kurser, volymer, nyheter och bolagsdata (gratis via yfinance)."""
from __future__ import annotations

import logging
from dataclasses import dataclass

import numpy as np
import pandas as pd

log = logging.getLogger(__name__)


@dataclass
class MarketData:
    close: pd.DataFrame   # index = datum, kolumner = tickers
    volume: pd.DataFrame

    def last_date(self) -> pd.Timestamp:
        return self.close.dropna(how="all").index[-1]

    def last_price(self, ticker: str) -> float | None:
        if ticker not in self.close:
            return None
        s = self.close[ticker].dropna()
        return float(s.iloc[-1]) if len(s) else None


def download(tickers: list[str], period: str = "14mo") -> MarketData:
    import yfinance as yf

    log.info("Hämtar kurser för %d instrument …", len(tickers))
    frames_c, frames_v = [], []
    for i in range(0, len(tickers), 200):  # i omgångar så att Yahoo inte stryper
        chunk = tickers[i : i + 200]
        df = yf.download(chunk, period=period, auto_adjust=True, progress=False,
                         threads=True, group_by="column")
        if df.empty:
            continue
        frames_c.append(df["Close"] if isinstance(df.columns, pd.MultiIndex) else df[["Close"]].rename(columns={"Close": chunk[0]}))
        frames_v.append(df["Volume"] if isinstance(df.columns, pd.MultiIndex) else df[["Volume"]].rename(columns={"Volume": chunk[0]}))
    close = pd.concat(frames_c, axis=1).sort_index()
    volume = pd.concat(frames_v, axis=1).sort_index()
    close = close.loc[:, close.notna().sum() > 0]
    log.info("Fick data för %d av %d", close.shape[1], len(tickers))
    return MarketData(close=close, volume=volume.reindex(columns=close.columns))


def headlines(ticker: str, n: int = 5) -> list[str]:
    """Senaste nyheterna: datum, rubrik, kort sammanfattning och källa.
    Tom lista om inget finns – då vet styrelsen det."""
    try:
        import yfinance as yf

        items = yf.Ticker(ticker).news or []
        out = []
        for it in items[:n]:
            c = it.get("content", it)
            title = c.get("title")
            if not title:
                continue
            date = str(c.get("pubDate") or c.get("providerPublishTime") or "")[:10]
            prov = c.get("provider")
            prov = prov.get("displayName") if isinstance(prov, dict) else (c.get("publisher") or "")
            summ = " ".join(str(c.get("summary") or c.get("description") or "").split())
            if len(summ) > 180:
                summ = summ[:177].rsplit(" ", 1)[0] + " …"
            line = f"{date} {title}"
            if summ and summ.lower() != title.lower():
                line += f" – {summ}"
            if prov:
                line += f" ({prov})"
            out.append(line)
        return out
    except Exception as e:  # noqa: BLE001
        log.debug("inga nyheter för %s: %s", ticker, e)
        return []


# ---------- bolagsdata (fundamenta) och rapporter ----------
def _num(x, n: int = 4):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return round(x, n) if np.isfinite(x) else None


def _day(x) -> str | None:
    """Datum som ÅÅÅÅ-MM-DD från datetime, date, Timestamp eller unix-tid."""
    if x is None:
        return None
    try:
        if isinstance(x, (int, float)):
            return str(pd.Timestamp(int(x), unit="s").date())
        return str(pd.Timestamp(x).date())
    except Exception:  # noqa: BLE001
        return None


def _row(df: pd.DataFrame, names: tuple[str, ...]) -> pd.Series | None:
    for nm in names:
        if df is not None and nm in df.index:
            s = pd.to_numeric(df.loc[nm], errors="coerce")
            if isinstance(s, pd.DataFrame):
                s = s.iloc[0]
            return s
    return None


def fundamentals(ticker: str, today: str, light: bool = False) -> dict:
    """Bolagsdata från Yahoo (gratis): värdering, tillväxt, lönsamhet, skuld, utdelning,
    analytikernas riktkurs, senaste rapporten (utfall mot förväntan) och nästa rapportdatum.
    Varje del hämtas för sig – saknas något står det i "saknas" så att styrelsen vet det.
    Alla andelar är decimaltal (0.12 = 12 %).
    light=True: bara nyckeltal och rapportutfall (för screening av hela universumet)."""
    import yfinance as yf

    out: dict = {}
    missing: list[str] = []
    tk = yf.Ticker(ticker)

    # 1) Nyckeltal
    try:
        info = tk.info or {}
    except Exception as e:  # noqa: BLE001
        log.debug("info saknas för %s: %s", ticker, e)
        info = {}
    qt = str(info.get("quoteType") or "").upper()
    out["typ"] = {"EQUITY": "aktie", "ETF": "fond (ETF)", "FUTURE": "terminskontrakt",
                  "INDEX": "index", "MUTUALFUND": "fond"}.get(qt, qt.lower() or None)
    if info.get("longName") or info.get("shortName"):
        out["namn"] = info.get("longName") or info.get("shortName")
    for k_out, k_in in (("sektor", "sector"), ("bransch", "industry"), ("land", "country")):
        if info.get(k_in):
            out[k_out] = info[k_in]
    desc = " ".join(str(info.get("longBusinessSummary") or "").split())
    if desc:
        out["verksamhet"] = desc if len(desc) <= 260 else desc[:257].rsplit(" ", 1)[0] + " …"

    price = _num(info.get("currentPrice") or info.get("regularMarketPrice"))
    if qt == "EQUITY":
        mcap = _num(info.get("marketCap"), 0)
        cur = info.get("financialCurrency") or info.get("currency") or ""
        nyckel = {
            "börsvärde_mdr": round(mcap / 1e9, 1) if mcap else None,
            "valuta": info.get("currency"),
            "pe_senaste_12m": _num(info.get("trailingPE"), 1),
            "pe_framåt": _num(info.get("forwardPE"), 1),
            "peg": _num(info.get("trailingPegRatio") or info.get("pegRatio"), 2),
            "p_b": _num(info.get("priceToBook"), 2),
            "ev_ebitda": _num(info.get("enterpriseToEbitda"), 1),
            "omsättningstillväxt": _num(info.get("revenueGrowth"), 3),
            "vinsttillväxt": _num(info.get("earningsGrowth"), 3),
            "bruttomarginal": _num(info.get("grossMargins"), 3),
            "rörelsemarginal": _num(info.get("operatingMargins"), 3),
            "vinstmarginal": _num(info.get("profitMargins"), 3),
            "avkastning_eget_kapital": _num(info.get("returnOnEquity"), 3),
            # Yahoo anger skuld/eget kapital i procent (45 = 0,45)
            "skuld_eget_kapital": _num(info["debtToEquity"] / 100, 2) if _num(info.get("debtToEquity")) is not None else None,
            "fritt_kassaflöde_mdr": (round(info["freeCashflow"] / 1e9, 2)
                                     if _num(info.get("freeCashflow")) is not None else None),
            "direktavkastning": _num(info.get("trailingAnnualDividendYield"), 4),
            "beta": _num(info.get("beta"), 2),
        }
        if cur and nyckel["valuta"] and cur != nyckel["valuta"]:
            nyckel["redovisningsvaluta"] = cur
        out["nyckeltal"] = {k: v for k, v in nyckel.items() if v is not None}
        if not any(k in out["nyckeltal"] for k in ("pe_senaste_12m", "pe_framåt", "vinstmarginal", "omsättningstillväxt")):
            missing.append("nyckeltal")

        target, n_an = _num(info.get("targetMeanPrice"), 2), info.get("numberOfAnalystOpinions")
        if target and price:
            out["analytiker"] = {"riktkurs_snitt": target, "uppsida_mot_riktkurs": _num(target / price - 1, 3),
                                 "antal": n_an, "rekommendation": info.get("recommendationKey")}
        else:
            missing.append("analytikernas riktkurs")
    elif qt == "ETF":
        etf = {"förvaltat_mdr_usd": round(info["totalAssets"] / 1e9, 1) if _num(info.get("totalAssets")) else None,
               # netExpenseRatio anges i procent (0,0945 = 0,0945 %), annualReportExpenseRatio som andel
               "årsavgift": (_num(info["netExpenseRatio"] / 100, 5) if _num(info.get("netExpenseRatio")) is not None
                             else _num(info.get("annualReportExpenseRatio"), 5)),
               "kategori": info.get("category")}
        out["nyckeltal"] = {k: v for k, v in etf.items() if v is not None}

    if qt in ("", "EQUITY"):
        # 2) Senaste rapporterna: vinst per aktie, utfall mot förväntan
        try:
            eh = tk.earnings_history
            if eh is not None and len(eh):
                eh = eh.sort_index().tail(4)
                rows = []
                for idx, rw in eh.iterrows():
                    act, est = _num(rw.get("epsActual"), 3), _num(rw.get("epsEstimate"), 3)
                    # räknas själv (Yahoos procentfält har bytt format mellan versioner)
                    surp = _num((act - est) / abs(est), 3) if act is not None and est else None
                    rows.append({"kvartal": _day(idx), "vinst_per_aktie": act, "förväntat": est,
                                 "överraskning": surp})
                out["senaste_rapporter"] = rows
        except Exception as e:  # noqa: BLE001
            log.debug("earnings_history saknas för %s: %s", ticker, e)
        if "senaste_rapporter" not in out:
            missing.append("rapportutfall mot förväntan")

        if light:
            return {k: v for k, v in out.items() if v not in (None, {}, [])} | (
                {"saknas": ["all bolagsdata"]} if not info else {})
        # 3) Senaste kvartalet mot samma kvartal i fjol (omsättning och resultat)
        try:
            q = tk.quarterly_income_stmt
            if q is not None and not q.empty:
                q = q.reindex(sorted(q.columns), axis=1)
                rev = _row(q, ("Total Revenue", "Operating Revenue"))
                ni = _row(q, ("Net Income", "Net Income Common Stockholders"))
                last = q.columns[-1]
                kv = {"period": _day(last)}
                for name, s in (("omsättning", rev), ("nettoresultat", ni)):
                    if s is None or pd.isna(s.get(last)):
                        continue
                    kv[f"{name}_mdr"] = round(float(s[last]) / 1e9, 2)
                    prev = [c for c in q.columns if 330 <= (pd.Timestamp(last) - pd.Timestamp(c)).days <= 400]
                    if prev and pd.notna(s.get(prev[-1])) and float(s[prev[-1]]) > 0:
                        kv[f"{name}_mot_fjol"] = _num(float(s[last]) / float(s[prev[-1]]) - 1, 3)
                if len(kv) > 1:
                    out["senaste_kvartalet"] = kv
        except Exception as e:  # noqa: BLE001
            log.debug("kvartalsdata saknas för %s: %s", ticker, e)
        if "senaste_kvartalet" not in out:
            missing.append("kvartalssiffror")

        # 4) Nästa rapport
        nxt = None
        try:
            cal = tk.calendar or {}
            ed = cal.get("Earnings Date") if isinstance(cal, dict) else None
            ed = ed if isinstance(ed, (list, tuple)) else [ed]
            days = sorted(d for d in (_day(x) for x in ed) if d and d >= today)
            nxt = days[0] if days else None
        except Exception as e:  # noqa: BLE001
            log.debug("kalender saknas för %s: %s", ticker, e)
        if not nxt:
            for k in ("earningsTimestampStart", "earningsTimestamp"):
                d = _day(info.get(k))
                if d and d >= today:
                    nxt = d
                    break
        if nxt:
            out["nästa_rapport"] = nxt
            out["börsdagar_till_rapport"] = int(np.busday_count(today, nxt))
        else:
            missing.append("nästa rapportdatum")

    if not info:
        missing.insert(0, "all bolagsdata")
    if missing:
        out["saknas"] = missing
    return {k: v for k, v in out.items() if v not in (None, {}, [])}


# ---------- syntetisk data för test utan internet ----------
def synthetic(tickers: list[str], end: str, days: int = 300, seed: int = 1) -> MarketData:
    # samma "historia" varje gång, avskuren vid end – så att flera testdagar hänger ihop
    import zlib

    full = pd.bdate_range(end="2027-12-31", periods=days + 600)
    days = len(full)
    idx = full
    close, vol = {}, {}
    for t in tickers:
        # egen slump per ticker – samma kurser oavsett vilka andra instrument som hämtas
        rng = np.random.default_rng(seed * 1_000_003 + zlib.crc32(t.encode()))
        drift = rng.normal(0.0003, 0.0008)
        sigma = rng.uniform(0.008, 0.03)
        start = {"USDSEK=X": 10.0, "EURSEK=X": 11.0}.get(t) or rng.uniform(20, 400)
        if t.endswith("SEK=X"):
            sigma, drift = 0.004, 0.0
        r = rng.normal(drift, sigma, days)
        close[t] = start * np.exp(np.cumsum(r))
        vol[t] = rng.lognormal(13, 0.4, days)
    c, v = pd.DataFrame(close, index=idx), pd.DataFrame(vol, index=idx)
    keep = idx <= pd.Timestamp(end)
    return MarketData(c[keep], v[keep])
