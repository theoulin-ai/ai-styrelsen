"""Bygger styrelsens webbsida (docs/index.html) – det levande dokumentet.

All data bäddas in i sidan som JSON, så sidan fungerar både på GitHub Pages och
som fristående fil. Mallen ligger i site/template.html.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _f(x, n=4):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return round(x, n) if math.isfinite(x) else None


def build_data(*, pf, cfg, date, data_date, nav, prev_nav, bench_rep, history, market, minutes,
               holdings_rep, cand_table, metrics, regions, md, meetings, repo_url) -> dict:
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

    hist = [{"d": r["data_date"], "nav": float(r["nav_sek"]),
             "b": {b["ticker"]: (float(r[b["ticker"]]) if r.get(b["ticker"]) not in (None, "") else None)
                   for b in cfg["benchmarks"]}} for r in history]

    return {
        "meta": {"date": date, "data_date": data_date, "meeting": pf.meetings, "start_date": pf.start_date,
                 "start": pf.start_capital_sek, "universe_n": len(metrics), "cand_n": len(cand_table),
                 "repo": repo_url, "models": cfg["models"]},
        "kpi": {"nav": round(nav, 2), "prev": prev_nav, "cash": round(pf.cash_sek, 2),
                "fees": round(sum(t["fee_sek"] for t in pf.trades), 2), "trades": len(pf.trades),
                "ai_cost": pf.total_cost_usd, "positions": len(pf.positions)},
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
        "date": date, "data_date": data_date,
        "analyst": {"counts": sig, "notes": [[t, b.get("signal"), b.get("text")] for t, b in list(briefs.items())[:40]
                                             if isinstance(b, dict)]},
        "sentiment": minutes.get("sentiment", {}),
        "bull": minutes.get("bull", ""), "bear": minutes.get("bear", ""), "risk": minutes.get("risk", ""),
        "chair": {k: chair.get(k) for k in ("summary", "lesson", "next", "policy", "policy_motivering")},
        "approved": approved, "rejected": rejected,
        "fills": [{k: f.get(k) for k in ("ticker", "status", "side", "price", "currency", "value_sek")} for f in fills],
        "cost": round(cost_usd, 4),
    }


def render(data: dict, out: Path, sample_note: str = "") -> None:
    tpl = (ROOT / "site" / "template.html").read_text()
    blob = json.dumps(data, ensure_ascii=False, default=str).replace("</", "<\\/")
    html = tpl.replace("/*__DATA__*/null", blob).replace("<!--__SAMPLE__-->", sample_note)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html)
    import shutil
    for f in ("apple-touch-icon.png", "icon-192.png", "icon-512.png", "manifest.webmanifest"):
        shutil.copy(ROOT / "site" / f, out.parent / f)
