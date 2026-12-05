"""Facit: hur styrelsens beslut har gått, räknat i kod – inte av styrelsen själv.

För varje köp, försäljning, bortvalt bolag och bevakat bolag: avkastning i kronor från
stängningskursen beslutsdagen till senaste stängning, jämfört med MSCI ACWI (i kronor) samma
period. Samma mätpunkter för båda, så att det är bedömningen som mäts och inte tidpunkten
under dagen eller avgifterna (de syns i portföljens resultat).

Få beslut och korta perioder säger nästan inget. Därför finns 'slutsatser_tillåtna': först
när underlaget räcker får styrelsen dra slutsatser om sin egen förmåga.
"""
from __future__ import annotations

import math

import pandas as pd

from .universe import currency_of

INDEX = "ACWI"
MIN_DECISIONS = 20       # beslut med facit innan styrelsen får dra slutsatser om sin förmåga
MIN_DAYS = 60            # och minst så många börsdagar sedan det äldsta


def _sek(md, t: str) -> pd.Series | None:
    if t not in md.close:
        return None
    s = md.close[t].dropna()
    if currency_of(t) == "USD":
        fx = md.close["USDSEK=X"].dropna() if "USDSEK=X" in md.close else None
        if fx is None or fx.empty:
            return None
        s = (s * fx.reindex(s.index).ffill()).dropna()
    return s if len(s) else None


def _since(s: pd.Series, date: str) -> tuple[float | None, int]:
    """Avkastning från stängningen beslutsdagen (eller närmast före) till senaste stängning."""
    d = pd.Timestamp(date)
    before = s[s.index <= d]
    if before.empty:
        return None, 0
    p0, p1 = float(before.iloc[-1]), float(s.iloc[-1])
    n = int((s.index > before.index[-1]).sum())
    if not (math.isfinite(p0) and math.isfinite(p1)) or p0 <= 0:
        return None, n
    return p1 / p0 - 1, n


def _r(x, n=4):
    return None if x is None else round(x, n)


def build(pf, md, limit: int = 30) -> dict:
    idx = _sek(md, INDEX)
    cache: dict[str, pd.Series | None] = {}

    def row(t: str, date: str, kind: str, why: str = "") -> dict | None:
        if t not in cache:
            cache[t] = _sek(md, t)
        s = cache[t]
        if s is None or idx is None:
            return None
        r, n = _since(s, date)
        ri, _ = _since(idx, date)
        if r is None or ri is None:
            return None
        out = {"ticker": t, "datum": date, "händelse": kind, "börsdagar": n,
               "avkastning_sek": _r(r), "acwi_sek": _r(ri), "mot_acwi": _r(r - ri)}
        if why:
            out["varför"] = why[:160]
        return out

    # köp och försäljningar: ett beslut per instrument och dag
    seen, trades = set(), []
    for x in pf.trades:
        k = (x["ticker"], x["date"], x["side"])
        if k in seen:
            continue
        seen.add(k)
        r = row(x["ticker"], x["date"], "köp" if x["side"] == "buy" else "sålt (positivt = kursen steg efter försäljningen)")
        if r:
            trades.append(r)
    avoided = [r for r in (row(a["ticker"], a["date"], "avstod", a.get("varför", "")) for a in pf.avoided) if r]
    watch = [r for r in (row(w["ticker"], w.get("sedan") or pf.start_date, "bevakas") for w in pf.watch) if r]

    buys = [r for r in trades if r["händelse"] == "köp"]
    judged = buys + avoided
    days = max([r["börsdagar"] for r in judged], default=0)
    hits = [r for r in buys if r["mot_acwi"] > 0]
    dodged = [r for r in avoided if r["mot_acwi"] < 0]
    enough = len(judged) >= MIN_DECISIONS and days >= MIN_DAYS
    summary = {
        "köp_med_facit": len(buys),
        "köp_som_slagit_acwi": len(hits),
        "köp_snitt_mot_acwi": _r(sum(r["mot_acwi"] for r in buys) / len(buys)) if buys else None,
        "bortval_med_facit": len(avoided),
        "bortval_som_gått_sämre_än_acwi": len(dodged),
        "äldsta_beslut_börsdagar": days,
        "slutsatser_tillåtna": enough,
        "kommentar": ("Underlaget räcker för att pröva styrelsens förmåga – men var ändå försiktig med slumpen."
                      if enough else
                      f"För tidigt för slutsatser om styrelsens förmåga: {len(judged)} beslut med facit "
                      f"(gräns {MIN_DECISIONS}) och äldsta beslutet {days} börsdagar gammalt (gräns {MIN_DAYS}). "
                      "Kortsiktiga kursrörelser är mest slump. Rätta bara rena misstag, ändra inte strategi på grund av resultat."),
    }
    return {"sammanfattning": summary, "köp_och_sälj": trades[-limit:], "bortvalda": avoided[-limit:],
            "bevakade": watch[-limit:], "mätt_så": "Kronor, stängning beslutsdagen → senaste stängning, mot MSCI ACWI (ACWI i kronor) samma period."}
