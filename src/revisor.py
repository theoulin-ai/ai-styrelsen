"""Revisorn – körs på söndagar (Actions → Revisorn). Går igenom hela historiken, håller
lärdomsboken ren och skriver en ärlig veckorapport till ägaren.

Test utan internet/API-nyckel:  python -m src.revisor --offline --fake-llm --root /tmp/test
"""
from __future__ import annotations

import argparse
import json
import logging
import os
from datetime import date as Date
from pathlib import Path

import yaml

from . import board, costctl, data, learning, report, site
from .portfolio import Portfolio

ROOT = Path(__file__).resolve().parent.parent
log = logging.getLogger("revisorn")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--fake-llm", action="store_true")
    ap.add_argument("--date", default=str(Date.today()))
    ap.add_argument("--root", default=str(ROOT))
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    cfg = yaml.safe_load((ROOT / "config.yaml").read_text())
    base = Path(a.root)
    state_p = base / "state/portfolio.json"
    if not state_p.exists():
        log.info("Ingen portfölj än.")
        return
    pf = Portfolio.load_or_new(state_p, cfg["portfolio"]["start_capital_sek"], a.date)
    if pf.audits and pf.audits[-1]["date"] == a.date:
        log.info("Revisorn har redan gått igenom veckan (%s).", a.date)
        return

    bench = cfg["benchmarks"][0]["ticker"]
    tickers = sorted({t["ticker"] for t in pf.trades} | set(pf.positions) | {bench, "USDSEK=X", "EURSEK=X"})
    md = data.synthetic(tickers, end=a.date) if a.offline else data.download(tickers, period="14mo")
    learning.measure(pf.trades, md, bench, cfg.get("lessons"))
    facit = learning.facit(pf.trades, md, bench, set(cfg["screening"].get("core_funds", [])), max_rows=300)
    nav = pf.nav(md)
    pf.lesson_book = learning.annotate(pf.lesson_book, pf.trades, a.date, cfg.get("lessons"))
    sida_p = base / "state/sida.json"
    sd = json.loads(sida_p.read_text()) if sida_p.exists() else None
    payload = {
        "datum": a.date, "ägarens_mål": cfg.get("goal"), "placeringspolicy": pf.policy,
        "läget": {"portföljvärde_sek": round(nav), "sedan_start_andelsvärde": round(pf.total_return(nav), 4),
                  "index_sedan_start": (sd or {}).get("bench_since"), "insatt_sek": round(pf.invested_sek()),
                  "ai_kostnad_usd_totalt": pf.total_cost_usd, "möten": pf.meetings},
        "lärdomsbok": pf.lesson_book,
        "arkiv": {"dagliga_lärdomar": [{"datum": x["date"], "text": x["text"]} for x in pf.lessons],
                  "strukna_regler": pf.lesson_archive, "bokens_ändringar": pf.lesson_book_history[-30:]},
        "facit": facit,
        "beslutslogg": pf.decision_log[-300:],
        "extramöten": pf.extra_meetings[-50:],
        "kostnadssteg": {"nu": cfg["cost_control"]["tiers"][pf.tier]["name"], "historik": pf.tier_history},
        "tidigare_revisioner": [{k: x.get(k) for k in ("date", "rapport", "mönster")} for x in pf.audits[-4:]],
        "max_regler": cfg["rules"].get("max_lessons", learning.MAX_RULES),
    }
    model = cfg.get("model_names", {}).get(cfg.get("revisor", {}).get("model", "opus"), cfg["models"].get("revisor"))
    llm = board.LLM(cfg["prices_usd_per_mtok"], fake=a.fake_llm,
                    effort=cfg.get("model_effort"), fallback=cfg.get("model_fallback"))
    txt = llm.ask(model, "revisor", json.dumps(payload, ensure_ascii=False, default=str), 16000)
    try:
        out = board.parse_json(txt)
    except Exception as e:  # noqa: BLE001
        log.error("Revisorns svar gick inte att läsa (%s) – inget ändras.", e)
        out = {"rapport": "Revisorns svar kunde inte tolkas – inget ändrades denna vecka."}

    changed = None
    lb = out.get("lärdomsbok")
    if lb:
        book = learning.apply_book(pf.lesson_book, lb, a.date, cfg["rules"].get("max_lessons", learning.MAX_RULES))
        if book is not None:
            book = learning.annotate(book, pf.trades, a.date, cfg.get("lessons"))
        if book is not None and book != pf.lesson_book:
            changed = (lb.get("ändring") if isinstance(lb, dict) else None) or "–"
            learning.set_book(pf, book, a.date, "revisorn", changed)
    cost = llm.cost_usd()
    pf.total_cost_usd = round(pf.total_cost_usd + cost, 4)
    costctl.log_cost(pf, a.date, cost, "revisor")
    audit = {"date": a.date, "rapport": out.get("rapport", ""), "mönster": out.get("mönster") or [],
             "till_styrelsen": out.get("till_styrelsen"), "ändring": changed, "antal_regler": len(pf.lesson_book),
             "kostnad_usd": round(cost, 4)}
    pf.audits.append(audit)
    pf.audits = pf.audits[-60:]
    pf.save(state_p)

    if sd:
        sd["audit"], sd["lesson_book"] = audit, pf.lesson_book
        sd["lesson_book_history"] = pf.lesson_book_history[-20:]
        sd["kpi"]["ai_cost"] = pf.total_cost_usd
        sd["kpi"]["credit"] = costctl.credit(pf, cfg, a.date)
        site.render(sd, base / "docs/index.html", pf=pf)
        sida_p.write_text(json.dumps(sd, ensure_ascii=False, default=str))
    (base / "logs").mkdir(parents=True, exist_ok=True)
    (base / "logs" / f"{a.date}-revisor.json").write_text(json.dumps(
        {"input": payload, "output": out, "usage": llm.usage}, ensure_ascii=False, indent=1, default=str))

    text = (f"📋 Revisorn {a.date}\n\n{audit['rapport']}\n\n"
            + (f"Lärdomsboken: {changed} ({len(pf.lesson_book)} regler)" if changed else "Lärdomsboken oförändrad.")
            + f"\n\nKostnad: {cost:.2f} USD")
    print(text)
    if not a.offline:
        gh = os.getenv("GITHUB_REPOSITORY", "")
        url = f"https://{gh.split('/')[0].lower()}.github.io/{gh.split('/')[1]}/#/styrelsen" if "/" in gh else None
        report.push("AI-styrelsen: revisorns veckorapport", text, url)


if __name__ == "__main__":
    main()
