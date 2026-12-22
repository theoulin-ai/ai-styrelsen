"""Bygger styrelsens webbsida (docs/index.html) – det levande dokumentet.

All data bäddas in i sidan som JSON, så sidan fungerar både på GitHub Pages och
som fristående fil. Mallen ligger i site/template.html.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import pandas as pd
from .universe import currency_of

ROOT = Path(__file__).resolve().parent.parent


def _f(x, n=4):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return round(x, n) if math.isfinite(x) else None


def build_data(*, pf, cfg, date, data_date, nav, prev_nav, bench_rep, history, market, minutes,
               holdings_rep, cand_table, metrics, regions, md, meetings, repo_url, facit=None, shadow=None) -> dict:
    briefs = minutes.get("analyst", {})
    sent = minutes.get("sentiment", {})

    def spark(t, n=90):
        if t not in md.close:
            return []
        s = md.close[t].dropna().iloc[-n:]
        return [_f(v, 3) for v in s]

    holdings = []
    for h in holdings_rep:
        t = h["ticker"]
        mm = metrics.loc[t] if t in metrics.index else None
        holdings.append({
            "t": t, "region": regions.get(t, "?"), "w": _f(h["weight"]), "v": round(h["value_sek"]),
            "pnl": _f(h["pnl"]), "d1": _f(mm["ret_1d"]) if mm is not None else None,
            "m1": _f(mm["ret_1m"]) if mm is not None else None, "spark": spark(t),
            "thesis": pf.theses.get(t, {}), "signal": (briefs.get(t) or {}).get("signal"),
            "note": (briefs.get(t) or {}).get("text"),
        })

    universe = []
    cand_set = {c["ticker"] for c in cand_table}
    for t, row in metrics.iterrows():
        if row.get("ret_12m") is None or not math.isfinite(row["ret_12m"]) or not math.isfinite(row["vol_ann"]):
            continue
        universe.append([t, regions.get(t, "?"), _f(row["ret_12m"], 3), _f(row["vol_ann"], 3),
                         1 if t in cand_set else 0, 1 if t in pf.positions else 0])

    cands = [{"t": c["ticker"], "region": c["region"], "why": c["varför_vald"], "d1": c["ret_1d"],
              "m1": c["ret_1m"], "y1": c["ret_12m"], "s200": c["vs_sma200"], "vol": c["vol_ann"],
              "signal": (briefs.get(c["ticker"]) or {}).get("signal"),
              "note": (briefs.get(c["ticker"]) or {}).get("text"),
              "mood": (sent.get("instrument") or {}).get(c["ticker"])} for c in cand_table]

    # "nav" i historiken = andelsvärde (start 100), så att insättningar inte syns som uppgång
    hist = [{"d": r["data_date"], "nav": float(r["nav_sek"]) / float(r.get("units") or pf.start_capital_sek / 100),
             "b": {b["ticker"]: (float(r[b["ticker"]]) if r.get(b["ticker"]) not in (None, "") else None)
                   for b in cfg["benchmarks"]}} for r in history]

    return {
        "meta": {"date": date, "data_date": data_date, "meeting": pf.meetings, "start_date": pf.start_date,
                 "start": pf.start_capital_sek, "universe_n": len(metrics), "cand_n": len(cand_table),
                 "repo": repo_url, "models": cfg["models"]},
        "kpi": {"nav": round(nav, 2), "prev": prev_nav, "cash": round(pf.cash_sek, 2),
                "fees": round(sum(t["fee_sek"] for t in pf.trades), 2), "trades": len(pf.trades),
                "ai_cost": pf.total_cost_usd, "positions": len(pf.positions),
                "ret": _f(pf.total_return(nav)), "invested": round(pf.invested_sek(), 2),
                "shadow": (shadow or {}).get("samma_insättningar_i_index_sek")},
        "deposits": pf.deposits,
        "deposit_plan": cfg.get("deposits"),
        "bench": [{"t": b["ticker"], "name": b["name"]} for b in cfg["benchmarks"]],
        "bench_since": [_f(b["since_start"]) for b in bench_rep],
        "history": hist,
        "market": [{"name": k, **v} for k, v in market.items()],
        "sentiment": {"mood": sent.get("läge"), "text": sent.get("marknad")},
        "holdings": holdings,
        "pending": pf.pending_orders,
        "watch": pf.watch,
        "policy": pf.policy,
        "policy_history": pf.policy_history,
        "rules": cfg["rules"],
        "decisions": pf.decision_log[-80:],
        "trades": pf.trades[-60:],
        "lessons": pf.lessons[-30:],
        "lesson_book": pf.lesson_book,
        "themes": pf.themes,
        "lesson_book_history": pf.lesson_book_history[-20:],
        "facit": facit,
        "next": pf.next_followup,
        "qa": pf.owner_qa[-20:],
        "candidates": cands,
        "universe": universe,
        "meetings": meetings[-40:],
    }


def meeting_record(date, data_date, minutes, approved, rejected, fills, cost_usd) -> dict:
    briefs = minutes.get("analyst", {})
    chair = minutes.get("chair", {})
    sig = {"positiv": 0, "neutral": 0, "negativ": 0}
    for b in briefs.values():
        if isinstance(b, dict) and b.get("signal") in sig:
            sig[b["signal"]] += 1
    return {
        "date": date, "data_date": data_date, "möte": minutes.get("möte"),
        "analyst": {"counts": sig, "notes": [[t, b.get("signal"), b.get("text")] for t, b in list(briefs.items())[:40]
                                             if isinstance(b, dict)]},
        "sentiment": minutes.get("sentiment", {}),
        "bull": minutes.get("bull", ""), "bear": minutes.get("bear", ""), "risk": minutes.get("risk", ""),
        "chair": {k: chair.get(k) for k in ("summary", "lesson", "next", "policy", "policy_motivering")},
        "spanare": {**{k: (minutes.get("spanare") or {}).get(k) for k in ("läge", "förslag", "spärrade")},
                    "ställning": minutes.get("spanarens_förslag") or {}},
        "approved": approved, "rejected": rejected,
        "fills": [{k: f.get(k) for k in ("ticker", "status", "side", "price", "currency", "value_sek")} for f in fills],
        "cost": round(cost_usd, 4),
    }


def render(data: dict, out: Path, sample_note: str = "", pf=None) -> None:
    """out = docs/index.html. Huvudsidan är den nya klienten (statiska filer i docs/, design av GPT) som
    läser docs/data/. Gamla sidan byggs som reserv i docs/gammal/ och skriver aldrig över huvudsidan."""
    _render_old(data, out.parent / "gammal" / "index.html", sample_note)
    # Nya sidan läser docs/data/. Får aldrig stoppa ett möte.
    try:
        from . import webdata
        webdata.write(data, pf, webdata.read_history(out.parent.parent), out.parent / "data",
                      base=out.parent.parent)
    except Exception:  # noqa: BLE001
        log.exception("docs/data kunde inte byggas – gamla sidan påverkas inte")


def _render_old(data: dict, out: Path, sample_note: str = "") -> None:
    tpl = (ROOT / "site" / "template.html").read_text()
    # Radarns hela universum och gamla protokoll behövs inte på sidan (finns kvar i state/)
    page = {**data, "universe": [], "meetings": (data.get("meetings") or [])[-30:]}
    blob = json.dumps(page, ensure_ascii=False, default=str, separators=(",", ":")).replace("</", "<\\/")
    html = tpl.replace("/*__DATA__*/null", blob).replace("<!--__SAMPLE__-->", sample_note)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html)
    import shutil
    for f in ("apple-touch-icon.png", "icon-192.png", "icon-512.png", "manifest.webmanifest"):
        shutil.copy(ROOT / "site" / f, out.parent / f)


# ---------------------------------------------------------------------------
# Kursgrafer för det vi äger, har lagt order på, har handlat eller bevakar.
# Hämtas separat (5 år dagskurser + 1 månad 30-minuters), utan justering för utdelning
# så att kurserna stämmer med våra affärskurser. Misslyckas hämtningen används
# mötets egna dagskurser (ca 14 månader) – sidan ska aldrig stoppa ett möte.
# ---------------------------------------------------------------------------
import logging

log = logging.getLogger(__name__)

KNOWN_NAMES = {
    "VT": "Vanguard Total World Stock ETF", "ACWI": "iShares MSCI ACWI ETF", "SPY": "SPDR S&P 500 ETF",
    "QQQ": "Invesco QQQ Trust", "XACT-OMXS30.ST": "XACT OMXS30", "^OMX": "OMXS30", "^GSPC": "S&P 500",
}
# (etikett, nyckel i mötets bolagsdata, nyckel i bolagsdatacachen, format)
FUND_ROWS = (
    ("Börsvärde", "börsvärde_mdr", "mcap", "mdr"), ("P/E", "pe_senaste_12m", "pe", "x"),
    ("P/E framåt", "pe_framåt", "pe_f", "x"), ("PEG", "peg", None, "x"), ("P/B", "p_b", None, "x"),
    ("EV/EBITDA", "ev_ebitda", None, "x"), ("Omsättningstillväxt", "omsättningstillväxt", "rev_g", "pct"),
    ("Vinsttillväxt", "vinsttillväxt", "earn_g", "pct"), ("Bruttomarginal", "bruttomarginal", "gm", "pct"),
    ("Rörelsemarginal", "rörelsemarginal", "om", "pct"), ("Vinstmarginal", "vinstmarginal", "pm", "pct"),
    ("Avkastning på eget kapital", "avkastning_eget_kapital", "roe", "pct"),
    ("Skuld / eget kapital", "skuld_eget_kapital", "de", "x"), ("Fritt kassaflöde", "fritt_kassaflöde_mdr", None, "mdr"),
    ("Direktavkastning", "direktavkastning", None, "pct"), ("Beta", "beta", None, "x"),
    ("Årsavgift", "årsavgift", None, "pct2"), ("Förvaltat kapital", "förvaltat_mdr_usd", None, "mdrusd"),
    ("Kategori", "kategori", None, "txt"),
)


def fund_entry(live: dict | None, cache: dict | None) -> dict | None:
    """Nyckeltal i ett fast format för sidan. Mötets färska bolagsdata går före cachen."""
    live = live if isinstance(live, dict) and live.get("nyckeltal") else None
    cache = cache if isinstance(cache, dict) else {}
    nk = (live or {}).get("nyckeltal") or {}
    rows = []
    for label, lk, ck, fmt in FUND_ROWS:
        v = nk.get(lk)
        if v is None and ck:
            v = cache.get(ck)
        if v is not None and v != "":
            rows.append([label, v if fmt == "txt" else _f(v, 4), fmt])
    if not rows and not live:
        return None
    out = {"typ": (live or cache).get("typ"), "sektor": (live or cache).get("sektor"),
           "bransch": (live or {}).get("bransch"), "land": (live or {}).get("land"),
           "about": (live or {}).get("verksamhet"), "rows": rows,
           "valuta": nk.get("valuta") or cache.get("valuta")}
    if live:
        out.update({"analyst": live.get("analytiker"), "reports": live.get("senaste_rapporter"),
                    "quarter": live.get("senaste_kvartalet"), "next_report": live.get("nästa_rapport")})
    return {k: v for k, v in out.items() if v not in (None, "", [], {})}


def chart_tickers(pf, extra=()) -> list[str]:
    ts = set(pf.positions) | {o["ticker"] for o in pf.pending_orders} | {t["ticker"] for t in pf.trades}
    ts |= {w["ticker"] for w in pf.watch if w.get("ticker")} | set(extra)
    return sorted(t for t in ts if t)


def _r(v):
    """Kurs med lagom många decimaler (sparar plats på sidan)."""
    v = float(v)
    return round(v, 2 if abs(v) >= 10 else 4)


def _series_daily(s) -> list:
    s = s.dropna()
    return [[str(d.date()), _r(v)] for d, v in s.items() if _f(v) is not None]


def _series_intraday(s) -> list:
    s = s.dropna()
    return [[int(pd_ts.timestamp()), _r(v)] for pd_ts, v in s.items() if _f(v) is not None]


def _pack(h: dict, years: float) -> dict:
    """Kompakt form för sidan: dagar räknas från ett startdatum, 30-minuterskurser i minuter från en start."""
    d = h.get("d") or []
    if years and d:
        cut = str((pd.Timestamp(d[-1][0]) - pd.Timedelta(days=int(365.25 * years))).date())
        d = [x for x in d if x[0] >= cut]
    out = {}
    if d:
        t0 = pd.Timestamp(d[0][0])
        out["d0"], out["do"] = d[0][0], [int((pd.Timestamp(x[0]) - t0).days) for x in d]
        out["dv"] = [x[1] for x in d]
    i = h.get("i") or []
    if i:
        out["i0"], out["io"] = i[0][0], [int((x[0] - i[0][0]) // 60) for x in i]
        out["iv"] = [x[1] for x in i]
    return out


def price_history(tickers: list[str], md=None, offline: bool = False) -> dict:
    """{ticker: {"d": [[ÅÅÅÅ-MM-DD, stängning], …], "i": [[unixtid, kurs], …]}}"""
    out = {t: {"d": [], "i": []} for t in tickers}
    if not tickers:
        return out
    if not offline:
        try:
            import yfinance as yf
            for key, kw in (("d", dict(period="5y", interval="1d")), ("i", dict(period="1mo", interval="30m"))):
                df = yf.download(tickers, auto_adjust=False, progress=False, threads=False, timeout=30, **kw)
                if df is None or df.empty:
                    continue
                close = df["Close"]
                if not hasattr(close, "columns"):
                    close = close.to_frame(tickers[0])
                for t in tickers:
                    if t in close:
                        out[t][key] = (_series_daily if key == "d" else _series_intraday)(close[t])
        except Exception as e:  # noqa: BLE001 – sidan får aldrig stoppa mötet
            log.warning("Kursgrafer: hämtningen misslyckades (%s) – använder mötets dagskurser.", e)
    if md is not None:
        for t in tickers:
            if len(out[t]["d"]) < 30 and t in md.close:
                out[t]["d"] = _series_daily(md.close[t])
    if offline and md is not None:
        # Testläge: 30-minuterskurser byggs av dagskurserna så att grafen går att prova
        import numpy as np
        import pandas as pd
        for t in tickers:
            if t not in md.close:
                continue
            s = md.close[t].dropna().iloc[-22:]
            pts, prev = [], None
            stockholm = currency_of(t) in ("SEK", "EUR")   # europeiska börstider
            for d, v in s.items():
                p0 = prev if prev is not None else v
                tz, h0 = ("Europe/Stockholm", 9) if stockholm else ("America/New_York", 9.5)
                for k in range(13):
                    ts = pd.Timestamp(d.date()).tz_localize(tz) + pd.Timedelta(hours=h0, minutes=30 * k)
                    w = (k + 1) / 13
                    noise = 1 + 0.002 * np.sin(k * 1.7 + v)
                    pts.append([int(ts.timestamp()), _f((p0 * (1 - w) + v * w) * noise, 4)])
                prev = v
            out[t]["i"] = pts
    return out


def _ts_ms(date: str, time: str | None) -> int | None:
    import pandas as pd
    try:
        return int(pd.Timestamp(f"{date} {time or '17:30'}").tz_localize("Europe/Stockholm").timestamp() * 1000)
    except Exception:  # noqa: BLE001
        return None


def positions_detail(pf, md) -> dict:
    """Antal, GAV (i instrumentets valuta och i kronor) och senaste kurs per innehav."""
    from .universe import currency_of
    out = {}
    for t, p in pf.positions.items():
        sh = p["shares"]
        buys = [x for x in pf.trades if x["ticker"] == t and x["side"] == "buy"]
        bsh = sum(x["shares"] for x in buys)
        gav = sum(x["shares"] * x["price"] for x in buys) / bsh if bsh else None
        last = md.last_price(t) if md is not None else None
        fx = None
        try:
            fx = pf.fx(md, currency_of(t))
        except Exception:  # noqa: BLE001
            pass
        out[t] = {"shares": _f(sh, 6), "cost": round(p["cost_sek"], 2), "gav": _f(gav, 4),
                  "gav_sek": _f(p["cost_sek"] / sh, 4) if sh else None, "last": _f(last, 4),
                  "cur": currency_of(t), "fx": _f(fx, 4)}
    return out


def enrich(sd: dict, pf, md, *, offline: bool = False, names: dict | None = None, fund: dict | None = None) -> dict:
    """Lägger till det instrumentsidorna behöver. Används av både mötet och kvällskörningen."""
    from .universe import currency_of
    tickers = chart_tickers(pf)
    hist = price_history(tickers, md=md, offline=offline)
    nm = dict(sd.get("names") or {})
    nm.update({k: v for k, v in KNOWN_NAMES.items()})
    nm.update({k: v for k, v in (names or {}).items() if v})
    fu = dict(sd.get("fund") or {})
    live, cache = (fund or {}).get("live", {}), (fund or {}).get("cache", {})
    for t in tickers:
        e = fund_entry(live.get(t), cache.get(t))
        if e and (live.get(t) or not fu.get(t)):
            fu[t] = e
    core = set(pf.positions) | {o["ticker"] for o in pf.pending_orders} | {x["ticker"] for x in pf.trades}
    sd["charts"] = {t: {"cur": currency_of(t), **_pack(hist[t], 5 if t in core else 1)} for t in tickers}
    sd["names"] = {t: nm[t] for t in tickers if nm.get(t)}
    sd["fund"] = {t: fu[t] for t in tickers if fu.get(t)}
    sd["positions"] = positions_detail(pf, md)
    sd["trades"] = [{**x, "ts": _ts_ms(x["date"], x.get("time"))} for x in pf.trades]
    return sd
