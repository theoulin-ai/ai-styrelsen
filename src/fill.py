"""Kvällskörning: bokför dagens affärer och uppdaterar sidan – utan styrelse, utan AI-anrop.

    python -m src.fill
Test utan internet:  python -m src.fill --offline --now 2026-12-02T21:30Z --root /tmp/test

Väntande ordrar genomförs till verklig kurs en timme efter börsens öppning (se execution.py).
Den här körningen gör det samma kväll, så att affärerna syns direkt. Missas den gör nästa
möte samma sak. Inget väntar eller inget har hänt → ingenting skrivs.
"""
from __future__ import annotations

import argparse
import csv
import json
import logging
import math
import os
from pathlib import Path

import pandas as pd
import yaml

from . import data, document, execution, report, site
from .portfolio import Portfolio
from .universe import region_of

ROOT = Path(__file__).resolve().parent.parent
log = logging.getLogger("styrelsen.kväll")
ACTION = {"buy": "Köp", "sell": "Sälj"}


def _f(x, n=4):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return round(x, n) if math.isfinite(x) else None


def kr(x: float) -> str:
    return f"{x:,.0f} kr".replace(",", " ")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true", help="syntetisk data (test)")
    ap.add_argument("--now", default=None, help="test: låtsas att klockan är detta (ISO)")
    ap.add_argument("--root", default=str(ROOT))
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    cfg = yaml.safe_load((ROOT / "config.yaml").read_text())
    base = Path(a.root)
    state_p = base / "state/portfolio.json"
    if not state_p.exists():
        log.info("Ingen portfölj än – inget att göra.")
        return
    pf = Portfolio.load_or_new(state_p, cfg["portfolio"]["start_capital_sek"], "")
    if not pf.pending_orders:
        log.info("Inga väntande beslut – inget att bokföra ikväll.")
        return

    now = pd.Timestamp(a.now) if a.now else pd.Timestamp.now(tz="UTC")
    if now.tzinfo is None:
        now = now.tz_localize("UTC")
    bench = cfg["benchmarks"]
    tickers = sorted({o["ticker"] for o in pf.pending_orders} | set(pf.positions) | {"USDSEK=X", "EURSEK=X"}
                     | {b["ticker"] for b in bench})
    if a.offline:
        md = data.synthetic(tickers, end=str(now.tz_convert(execution.STHLM).date()))
    else:
        md = data.download(tickers, period="6mo")
    ex = cfg.get("execution", {})
    quoter = execution.Quoter(md, now, ex.get("delay_minutes", 60), ex.get("window_minutes", 30),
                              fetch=execution.synthetic_intraday(md.close) if a.offline else execution.yahoo_intraday)
    fills = pf.fill_pending(md, cfg["rules"], cfg["costs"], quoter)
    if not fills:
        log.info("Inget att bokföra än (%d order väntar på sin tidpunkt).", len(pf.pending_orders))
        return
    pf.unreported_fills += fills
    done = [f for f in fills if f.get("status") == "fylld"]
    for f in fills:
        log.info("%s %s: %s %s", f.get("action"), f["ticker"], f["status"],
                 f"{f.get('date')} {f.get('time')} @ {f.get('price')} {f.get('currency')}" if f.get("price") else "")

    # ---------- värdering efter affärerna (senaste stängningskurs) ----------
    nav = pf.nav(md)
    sida_p = base / "state/sida.json"
    sd = json.loads(sida_p.read_text()) if sida_p.exists() else None
    hist_p = base / "state/history.csv"
    Portfolio.migrate_history(hist_p, pf.start_capital_sek)
    history = list(csv.DictReader(hist_p.open())) if hist_p.exists() else []
    fx = pf.fx(md, "USD")
    bench_rep = []
    for b in bench:
        p = md.last_price(b["ticker"])
        now_v = p * (fx if b["currency"] == "USD" else 1) if p else None
        p0 = float(history[0][b["ticker"]]) if history and history[0].get(b["ticker"]) not in (None, "") else None
        bench_rep.append({"name": b["name"], "since_start": (now_v / p0 - 1) if now_v and p0 else None})
    prev_nav = Portfolio.adj_prev_nav(history[-1] if history else None, pf.units)
    data_date = str(md.last_date().date())
    today = str(now.tz_convert(execution.STHLM).date())

    old = {h["t"]: h for h in (sd or {}).get("holdings", [])}
    hold_rep, holdings = [], []
    for t, p in pf.positions.items():
        v = pf.value_of(t, md)
        hold_rep.append({"ticker": t, "value_sek": v, "weight": v / nav, "pnl": v / p["cost_sek"] - 1})
        s = md.close[t].dropna() if t in md.close else pd.Series(dtype=float)
        o = old.get(t, {})
        holdings.append({
            "t": t, "region": o.get("region") or region_of(t),
            "w": _f(v / nav), "v": round(v), "pnl": _f(v / p["cost_sek"] - 1),
            "d1": _f(s.iloc[-1] / s.iloc[-2] - 1) if len(s) > 1 else None,
            "m1": _f(s.iloc[-1] / s.iloc[-22] - 1) if len(s) > 22 else None,
            "spark": [_f(x, 3) for x in s.iloc[-90:]], "thesis": pf.theses.get(t, {}),
            "signal": o.get("signal"), "note": o.get("note"),
        })

    # ---------- webbsidan ----------
    if sd:
        sd["kpi"].update({"nav": round(nav, 2), "cash": round(pf.cash_sek, 2), "ret": _f(pf.total_return(nav)),
                          "fees": round(sum(t["fee_sek"] for t in pf.trades), 2), "trades": len(pf.trades),
                          "positions": len(pf.positions)})
        sd["meta"]["updated"] = f"{today} – affärer bokförda efter möte {pf.meetings}"
        sd["bench_since"] = [_f(b["since_start"]) for b in bench_rep]
        sd.update({"holdings": holdings, "pending": pf.pending_orders, "decisions": pf.decision_log[-80:]})
        site.enrich(sd, pf, md, offline=a.offline)
        site.render(sd, base / "docs/index.html", pf=pf)
        sida_p.write_text(json.dumps(sd, ensure_ascii=False, default=str))
    else:
        log.warning("state/sida.json saknas – sidan uppdateras vid nästa möte.")

    # ---------- levande dokumentet ----------
    gh = os.getenv("GITHUB_REPOSITORY", "")
    repo_url = f"{os.getenv('GITHUB_SERVER_URL')}/{gh}" if gh else None
    site_url = f"https://{gh.split('/')[0].lower()}.github.io/{gh.split('/')[1]}/" if "/" in gh else None
    doc = document.build(pf, date=today, data_date=data_date, nav=nav, prev_nav=prev_nav, bench=bench_rep,
                         holdings=hold_rep, weights={h["ticker"]: h["weight"] for h in hold_rep}, rules=cfg["rules"],
                         reports_dir=base / "reports", has_chart=(base / "state/utveckling.svg").exists(),
                         repo_url=repo_url, facit=(sd or {}).get("facit"),   # facit från morgonens möte
                         shadow={"index": bench[0]["name"],
                                 "samma_insättningar_i_index_sek": ((sd or {}).get("kpi") or {}).get("shadow")})
    (base / "STYRELSEN.md").write_text(doc)
    pf.save(state_p)

    # ---------- notis ----------
    lines = []
    for f in fills:
        if f.get("status") == "fylld":
            lines.append(f"{ACTION[f['side']]} {f['ticker']} {f['date']} {f['time']}: {f['shares']} st @ "
                         f"{f['price']} {f['currency']} = {kr(f['value_sek'])} (avgift {kr(f['fee_sek'])})"
                         + ("" if f["price_source"] == "minutdata" else f" – {f['price_source']}"))
        else:
            lines.append(f"{f['ticker']}: {f['status']}")
    lines.append(f"Portföljen: {kr(nav)} · kontanter {kr(pf.cash_sek)}")
    if pf.pending_orders:
        lines.append(f"{len(pf.pending_orders)} beslut väntar fortfarande.")
    text = "\n".join(lines)
    print(text)
    if not a.offline:
        n = len(done)
        title = (f"AI-styrelsen: {n} affär{'er' if n != 1 else ''} genomförd{'a' if n != 1 else ''}" if n
                 else "AI-styrelsen: beslut kunde inte genomföras")
        report.push(title, text, site_url)


if __name__ == "__main__":
    main()
