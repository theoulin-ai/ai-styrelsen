"""Kör ett styrelsemöte:  python -m src.main
Test utan internet/API-nyckel:  python -m src.main --offline --fake-llm --date 2026-12-01 --root /tmp/test
"""
from __future__ import annotations

import argparse
import csv
import json
import logging
import math
import os
import time
from datetime import date as Date, datetime, timezone
from pathlib import Path

import pandas as pd
import yaml

from . import board, data, document, execution, fundcache, learning, report, screen, site
from .portfolio import Portfolio
from .universe import build_universe, currency_of, SWEDEN, ENERGY_AND_BROAD, US_FALLBACK

ROOT = Path(__file__).resolve().parent.parent
log = logging.getLogger("styrelsen")
METRIC_KEYS = ("price", "ret_1d", "ret_5d", "ret_1m", "ret_3m", "ret_12m", "vol_ann",
               "vs_sma50", "vs_sma200", "from_52w_high", "volume_ratio")


def r(x, n=4):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return round(x, n) if math.isfinite(x) else None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true", help="syntetisk data (test)")
    ap.add_argument("--fake-llm", action="store_true", help="fejkad styrelse (test, gratis)")
    ap.add_argument("--date", default=str(Date.today()))
    ap.add_argument("--root", default=str(ROOT), help="var state/logs/reports sparas")
    ap.add_argument("--now", default=None, help="test: låtsas att klockan är detta (ISO, t.ex. 2026-12-02T05:00Z)")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    cfg = yaml.safe_load((ROOT / "config.yaml").read_text())
    base = Path(a.root)
    state_p, hist_p = base / "state/portfolio.json", base / "state/history.csv"
    gh = os.getenv("GITHUB_REPOSITORY", "")
    site_url = f"https://{gh.split('/')[0].lower()}.github.io/{gh.split('/')[1]}/" if "/" in gh else None
    repo_url = (f"{os.getenv('GITHUB_SERVER_URL')}/{os.getenv('GITHUB_REPOSITORY')}"
                if os.getenv("GITHUB_REPOSITORY") else None)

    # ---------- 1. Universum och data ----------
    regions = ({t: "US" for t in US_FALLBACK} | {t: "ETF" for t in ENERGY_AND_BROAD} | {t: "SE" for t in SWEDEN}
               if a.offline else build_universe())
    pf = Portfolio.load_or_new(state_p, cfg["portfolio"]["start_capital_sek"], a.date)
    bench_t = [b["ticker"] for b in cfg["benchmarks"]]
    extra = (list(cfg["market_overview"]) + bench_t + ["USDSEK=X"] + list(pf.positions)
             + [o["ticker"] for o in pf.pending_orders] + [w["ticker"] for w in pf.watch]
             + [t["ticker"] for t in pf.trades])   # även sålda – för facit
    all_t = sorted(set(regions) | set(extra))
    md = data.synthetic(all_t, end=a.date) if a.offline else data.download(all_t)
    if not a.offline:
        # Körs mötet medan börserna är öppna (t.ex. manuellt på dagen) är dagens "kurs" inte en
        # stängningskurs. Då används bara hela börsdagar – annars blandas halva dagar in.
        now = datetime.now(timezone.utc)
        if now.hour < 22 and str(md.last_date().date()) >= str(now.date()):
            cut = md.close.index < pd.Timestamp(now.date())
            md = data.MarketData(close=md.close[cut], volume=md.volume[cut])
            log.info("Börserna är inte stängda än – använder stängningskurser t.o.m. %s", md.last_date().date())
    data_date = str(md.last_date().date())

    history = list(csv.DictReader(hist_p.open())) if hist_p.exists() else []
    if history and history[-1]["data_date"] >= data_date:
        # Undantag: ett möte som hölls samma dag som sin börsdata (manuell körning på dagen,
        # innan stängning) räknas inte som att den dagen är avklarad.
        same_day = history[-1]["date"] == history[-1]["data_date"] == data_date and a.date > history[-1]["date"]
        if not same_day:
            log.info("Ingen ny börsdata sedan %s – inget möte idag.", history[-1]["data_date"])
            return
        log.info("Förra mötet hölls under börsdagen %s – nu finns stängningskurser, mötet hålls.", data_date)

    # ---------- 2. Genomför förra mötets beslut (om kvällskörningen inte redan gjort det) ----------
    now = (pd.Timestamp(a.now) if a.now else pd.Timestamp(f"{a.date}T05:00:00+00:00") if a.offline
           else pd.Timestamp.now(tz="UTC"))
    ex = cfg.get("execution", {})
    quoter = execution.Quoter(md, now, ex.get("delay_minutes", 60), ex.get("window_minutes", 30),
                              fetch=execution.synthetic_intraday(md.close) if a.offline else execution.yahoo_intraday)
    fills = pf.fill_pending(md, cfg["rules"], cfg["costs"], quoter) if pf.pending_orders else []
    # allt som genomförts sedan förra mötet – även det som kvällskörningen bokförde
    fills_all = pf.unreported_fills + fills
    pf.unreported_fills = []
    nav = pf.nav(md)

    # ---------- 3. Screening (kurs + bolagsdata för hela universumet) ----------
    sc = cfg["screening"]
    m = screen.metrics(md, list(regions), sc["min_history_days"])
    fc_path = base / "state/bolagsdata.json"
    fcache = fundcache.load(fc_path)
    fstats = {}
    if not a.offline:
        fcfg = cfg.get("fundamentals", {})
        stocks = [t for t in m.index if regions.get(t) in ("SE", "US")]
        fstats = fundcache.refresh(fcache, stocks, data_date, fcfg.get("max_age_days", 7),
                                   max_n=fcfg.get("max_per_meeting", 400),
                                   time_budget_s=fcfg.get("time_budget_s", 300))
        fundcache.save(fc_path, fcache)
    usdsek = md.last_price("USDSEK=X")
    fund = screen.fundamentals_frame(fcache, m.index, usdsek, data_date)
    core = [t for t in sc.get("core_funds", []) if t in m.index]
    cands = screen.pick_candidates(m, regions, sc["candidates"], sc["min_swedish"],
                                   exclude=set(pf.positions) | {w["ticker"] for w in pf.watch} | set(core),
                                   fund=fund, lenses=sc.get("lenses"))
    log.info("%d instrument granskade (%d med bolagsdata), %d kandidater: %s", len(m), len(fund), len(cands),
             {k: int(v) for k, v in cands.why.value_counts().items()})

    # Nyheter och bolagsdata för alla som styrelsen granskar (kandidater, bevakning, innehav)
    review = list(dict.fromkeys(list(cands.index) + [w["ticker"] for w in pf.watch] + list(pf.positions) + core))
    if a.offline:
        extra_data = {t: {"nyheter": [], "bolagsdata": {"saknas": ["all bolagsdata (testläge utan internet)"]}}
                      for t in review}
    else:
        from concurrent.futures import ThreadPoolExecutor

        def fetch(t: str) -> tuple[str, dict]:
            fd: dict = {}
            for attempt in range(2):
                try:
                    fd = data.fundamentals(t, data_date)
                except Exception as e:  # noqa: BLE001
                    log.warning("Bolagsdata för %s gick inte att hämta: %s", t, e)
                    fd = {"saknas": ["all bolagsdata"]}
                if "all bolagsdata" not in " ".join(fd.get("saknas", [])) or attempt:
                    break
                time.sleep(20)                    # Yahoo kan spärra en stund – försök igen
            if "all bolagsdata" in " ".join(fd.get("saknas", [])) and t in fcache:
                # Hellre de sparade nyckeltalen än inget alls – med datum så att styrelsen vet
                fd = {"obs": f"Färsk hämtning misslyckades – sparade nyckeltal från {fcache[t].get('hämtad')}",
                      "sparade_nyckeltal": {fundcache.NAMES.get(k, k): v for k, v in fcache[t].items() if k != "hämtad"}}
            return t, {"nyheter": data.headlines(t), "bolagsdata": fd}

        with ThreadPoolExecutor(max_workers=3) as pool:
            extra_data = dict(pool.map(fetch, review))
        n_ok = sum(1 for v in extra_data.values() if "all bolagsdata" not in " ".join(v["bolagsdata"].get("saknas", [])))
        log.info("Bolagsdata hämtad för %d av %d instrument", n_ok, len(review))

    def row(t: str, extra_fields: dict) -> dict:
        d = {"ticker": t, "region": regions.get(t, "?"), "valuta": currency_of(t), **extra_fields}
        for k in METRIC_KEYS:
            d[k] = r(m.loc[t, k]) if t in m.index else None
        d.update(extra_data.get(t, {}))
        return d

    cand_table = [row(t, {"varför_vald": cands.loc[t, "why"]}) for t in cands.index]
    cand_table += [row(w["ticker"], {"varför_vald": f"bevakningslistan: {w.get('varför', '')}"})
                   for w in pf.watch if w["ticker"] in m.index and w["ticker"] not in pf.positions]
    have = {c["ticker"] for c in cand_table} | set(pf.positions)
    cand_table += [row(t, {"varför_vald": "indexfond – alltid valbar"}) for t in core if t not in have]
    weights = pf.weights(md) if pf.positions else {}
    holdings = []
    for t, p in pf.positions.items():
        val = pf.value_of(t, md)
        holdings.append(row(t, {"vikt": r(weights[t], 3), "värde_sek": round(val),
                                "resultat": r(val / p["cost_sek"] - 1, 3),
                                "investeringstes": pf.theses.get(t)}))

    market = {}
    for t, name in cfg["market_overview"].items():
        s = md.close[t].dropna() if t in md.close else None
        if s is not None and len(s) > 22:
            market[name] = {"senast": r(s.iloc[-1], 3), "1d": r(s.iloc[-1] / s.iloc[-2] - 1),
                            "1m": r(s.iloc[-1] / s.iloc[-22] - 1)}

    q_path = base / "FRAGOR_TILL_STYRELSEN.md"
    q_template = (ROOT / "FRAGOR_TILL_STYRELSEN.md").read_text().split("\n---", 1)[0] + "\n---\n"
    owner_q = ""
    if q_path.exists():
        parts = q_path.read_text().split("\n---", 1)
        owner_q = parts[1].strip() if len(parts) > 1 else ""

    # Hur går det mot index? (samma beräkning som i rapporten, men före mötet)
    fx_now = pf.fx(md, "USD")
    first_row = history[0] if history else None
    vs_index = {"portföljen": r(nav / pf.start_capital_sek - 1)}
    for b in cfg["benchmarks"]:
        p_now = md.last_price(b["ticker"])
        p_now = p_now * (fx_now if b["currency"] == "USD" else 1) if p_now else None
        p0 = float(first_row[b["ticker"]]) if first_row and first_row.get(b["ticker"]) not in (None, "") else None
        vs_index[b["name"]] = r(p_now / p0 - 1) if p_now and p0 else None

    facit = learning.facit(pf.trades, md, cfg["benchmarks"][0]["ticker"], set(sc.get("core_funds", [])))
    memory = {
        "ägarens_mål": cfg.get("goal"),
        "sedan_start_i_sek": vs_index,
        "ägarens_frågor": owner_q or None,
        "tidigare_frågor_och_svar": pf.owner_qa[-5:],
        "portfölj": {"värde_sek": round(nav), "kontanter_sek": round(pf.cash_sek),
                     "kontantandel": r(pf.cash_sek / nav, 3), "antal_innehav": len(pf.positions),
                     "sedan_start": r(nav / pf.start_capital_sek - 1), "startdatum": pf.start_date,
                     "möte_nr": pf.meetings + 1},
        "placeringspolicy": pf.policy,
        "investeringsteser": pf.theses,
        "bevakningslista": pf.watch,
        "att_följa_upp": pf.next_followup,
        "senaste_beslut": pf.decision_log[-15:],
        # Lärdomsboken = styrelsens samlade regler (följer med till varje möte, inget faller bort).
        # Är den tom byggs den av ALLA dagliga lärdomar sedan start.
        "lärdomsbok": pf.lesson_book,
        "dagliga_lärdomar": [{"datum": x["date"], "text": x["text"]}
                             for x in (pf.lessons if not pf.lesson_book else pf.lessons[-10:])],
        "facit": facit,
        "genomfört_sedan_förra_mötet": [{k: f.get(k) for k in ("ticker", "status", "side", "date", "time", "price", "value_sek")}
                                         for f in fills_all],
        "väntar_fortfarande": [{k: o.get(k) for k in ("ticker", "action", "target_weight", "decided")} for o in pf.pending_orders],
        "så_genomförs_beslut": (f"Era beslut genomförs i dag, {ex.get('delay_minutes', 60)} min efter börsens öppning: "
                                "Stockholm 10:00, USA 10:30 New York-tid (16:30 svensk tid), till den verkliga kursen då. "
                                "Storleken räknas på kurserna i underlaget. Affärerna sker i tidsordning, så pengar från "
                                "en försäljning i USA finns inte för ett köp i Stockholm samma dag."),
    }

    # ---------- 4. Styrelsemötet ----------
    llm = board.LLM(cfg["prices_usd_per_mtok"], fake=a.fake_llm)
    minutes = board.run_board(llm, cfg["models"], cand_table, holdings, memory, market, cfg["rules"])
    chair = minutes["chair"]
    allowed = {c["ticker"] for c in cand_table} | set(pf.positions)
    approved, rejected = pf.validate(chair.get("decisions", []), md, cfg["rules"], allowed)
    new_t = {d["ticker"] for d in approved}
    pf.pending_orders = ([o for o in pf.pending_orders if o["ticker"] not in new_t]
                         + [{**d, "decided": a.date, "decided_at": now.isoformat(), "data_date": data_date, "nav_ref": round(nav, 2),
                             "plan": execution.plan_text(d["ticker"], ex.get("delay_minutes", 60))} for d in approved])

    # ---------- 5. Styrelsens dokumentation ----------
    pf.meetings += 1
    pf.total_cost_usd = round(pf.total_cost_usd + llm.cost_usd(), 4)
    if chair.get("policy"):
        pf.policy = chair["policy"]
        pf.policy_history.append({"date": a.date, "text": chair["policy"],
                                  "motivering": chair.get("policy_motivering")})
    keep = set(pf.positions) | {d["ticker"] for d in approved if d["action"] == "buy"}
    for t, th in (chair.get("theses") or {}).items():
        if t in keep and isinstance(th, dict):
            pf.theses[t] = {**pf.theses.get(t, {"sedan": a.date}), **th}
    for d in approved:
        pf.decision_log.append({"date": a.date, "ticker": d["ticker"], "action": d["action"],
                                "target_weight": d["target_weight"], "reason": d.get("reason", ""),
                                "status": "väntar"})
    for note in rejected:
        pf.decision_log.append({"date": a.date, "ticker": note.split(":")[0], "action": "spärrad",
                                "target_weight": None, "reason": note, "status": "spärrad"})
    if not approved:
        pf.decision_log.append({"date": a.date, "ticker": "", "action": "hold", "target_weight": None,
                                "reason": chair.get("summary", ""), "status": "–"})
    old_since = {w["ticker"]: w.get("sedan") for w in pf.watch}
    pf.watch = [{"ticker": w["ticker"], "varför": w.get("varför", ""), "sedan": old_since.get(w["ticker"], a.date)}
                for w in (chair.get("watch") or []) if isinstance(w, dict) and w.get("ticker") in m.index][:10]
    if chair.get("lesson"):
        pf.lessons.append({"date": a.date, "text": chair["lesson"]})
    book = learning.apply_book(pf.lesson_book, chair.get("lärdomsbok"), a.date) if chair.get("lärdomsbok") else None
    if book is not None and book != pf.lesson_book:
        lb = chair["lärdomsbok"]
        pf.lesson_book = book
        pf.lesson_book_history.append({"date": a.date, "antal": len(book),
                                       "ändring": (lb.get("ändring") if isinstance(lb, dict) else None) or "–"})
    pf.next_followup = chair.get("next") or ""
    answered = bool(owner_q)
    if owner_q:
        pf.owner_qa.append({"date": a.date, "fråga": owner_q,
                            "svar": chair.get("svar_till_ägaren") or "Styrelsen lämnade inget svar."})
        q_path.write_text(q_template)

    # ---------- 6. Jämförelseindex (i SEK) och historik ----------
    fx = pf.fx(md, "USD")
    bench_now = {}
    for b in cfg["benchmarks"]:
        p = md.last_price(b["ticker"])
        bench_now[b["ticker"]] = p * (fx if b["currency"] == "USD" else 1) if p else None
    first = history[0] if history else None
    bench_rep = []
    for b in cfg["benchmarks"]:
        now = bench_now[b["ticker"]]
        start = float(first[b["ticker"]]) if first and first.get(b["ticker"]) not in (None, "") else now
        bench_rep.append({"name": b["name"], "since_start": (now / start - 1) if now and start else None})

    prev_nav = float(history[-1]["nav_sek"]) if history else None
    new_row = {"date": a.date, "data_date": data_date, "nav_sek": round(nav, 2),
               "cash_sek": round(pf.cash_sek, 2), "cost_usd": round(llm.cost_usd(), 4),
               **{k: (round(v, 4) if v else "") for k, v in bench_now.items()}}
    hist_p.parent.mkdir(parents=True, exist_ok=True)
    write_header = not hist_p.exists()
    with hist_p.open("a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(new_row))
        if write_header:
            w.writeheader()
        w.writerow(new_row)

    # ---------- 7. Rapport, protokoll och levande dokument ----------
    full = report.build_full(date=a.date, data_date=data_date, nav=nav, start=pf.start_capital_sek,
                             prev_nav=prev_nav, bench=bench_rep, market=market, minutes=minutes, fills=fills_all,
                             approved=approved, rejected=rejected, holdings=holdings, cand_table=cand_table,
                             pf=pf, cost_usd=llm.cost_usd(), n_universe=len(m), facit=facit)
    (base / "reports").mkdir(parents=True, exist_ok=True)
    (base / "reports" / f"{a.date}.md").write_text(full)
    (base / "logs").mkdir(parents=True, exist_ok=True)
    (base / "logs" / f"{a.date}.json").write_text(json.dumps(
        {"date": a.date, "data_date": data_date, "candidates": cand_table, "holdings": holdings,
         "market": market, "memory_before": memory, "minutes": minutes, "approved": approved,
         "rejected": rejected, "fills": fills_all, "usage": llm.usage, "calls": llm.calls,
         "bolagsdata_uppdatering": fstats, "kandidater_per_lins": {k: int(v) for k, v in cands.why.value_counts().items()}}, ensure_ascii=False, indent=2, default=str))

    hold_rep = [{"ticker": t, "value_sek": pf.value_of(t, md), "weight": pf.value_of(t, md) / nav,
                 "pnl": pf.value_of(t, md) / p["cost_sek"] - 1} for t, p in pf.positions.items()]
    has_chart = document.chart(hist_p, base / "state/utveckling.svg",
                               [(b["ticker"], b["name"]) for b in cfg["benchmarks"]], pf.start_capital_sek)
    doc = document.build(pf, date=a.date, data_date=data_date, nav=nav, prev_nav=prev_nav, bench=bench_rep,
                         holdings=hold_rep, weights=weights, rules=cfg["rules"], reports_dir=base / "reports",
                         has_chart=has_chart, repo_url=repo_url, facit=facit)
    (base / "STYRELSEN.md").write_text(doc)

    # Webbsidan (det levande dokumentet i snygg form) – docs/index.html
    meet_p = base / "state/meetings.json"
    meetings = json.loads(meet_p.read_text()) if meet_p.exists() else []
    meetings.append(site.meeting_record(a.date, data_date, minutes, approved, rejected, fills_all, llm.cost_usd()))
    meet_p.write_text(json.dumps(meetings[-120:], ensure_ascii=False, indent=1, default=str))
    history_all = list(csv.DictReader(hist_p.open()))
    sdata = site.build_data(pf=pf, cfg=cfg, date=a.date, data_date=data_date, nav=nav, prev_nav=prev_nav,
                            bench_rep=bench_rep, history=history_all, market=market, minutes=minutes,
                            holdings_rep=hold_rep, cand_table=cand_table, metrics=m, regions=regions, md=md,
                            meetings=meetings, repo_url=repo_url, facit=facit)
    # Instrumentsidor: kursgrafer, namn, nyckeltal och positioner (behåll namn/nyckeltal från förra mötet)
    sida_old = base / "state/sida.json"
    try:
        old = json.loads(sida_old.read_text()) if sida_old.exists() else {}
    except Exception:  # noqa: BLE001
        old = {}
    sdata["names"], sdata["fund"] = old.get("names", {}), old.get("fund", {})
    bd = {t: (v.get("bolagsdata") or {}) for t, v in extra_data.items()}
    site.enrich(sdata, pf, md, offline=a.offline, names={t: f.get("namn") for t, f in bd.items()},
                fund={"live": bd, "cache": {t: fcache[t] for t in site.chart_tickers(pf) if t in fcache}})
    site.render(sdata, base / "docs/index.html")
    # sparas så att kvällskörningen (src/fill.py) kan uppdatera sidan efter affärer utan nytt möte
    (base / "state/sida.json").write_text(json.dumps(sdata, ensure_ascii=False, default=str))
    (base / "docs/.nojekyll").write_text("")
    pf.save(state_p)

    short = report.build_short(date=a.date, nav=nav, start=pf.start_capital_sek, prev_nav=prev_nav,
                               bench=bench_rep, approved=approved, fills=fills_all, chair=chair, repo_url=repo_url, site_url=site_url)
    # Notis bara när något händer i portföljen (eller varje dag om notify: daily i config.yaml)
    done = [f for f in fills if f.get("status") == "fylld"]
    broken = [t for t, th in pf.theses.items() if th.get("status") == "bruten"]
    changed = bool(done or approved or broken or chair.get("policy") or answered)
    if not a.offline:
        if changed or cfg.get("notify", "changes") == "daily":
            parts = []
            if done:
                parts.append(f"{len(done)} affär{'er' if len(done) > 1 else ''} genomförd{'a' if len(done) > 1 else ''}")
            if approved:
                parts.append(f"{len(approved)} nytt beslut" if len(approved) == 1 else f"{len(approved)} nya beslut")
            if broken:
                parts.append("tes bruten: " + ", ".join(broken))
            if answered:
                parts.append("styrelsen har svarat dig")
            title = "AI-styrelsen: " + (", ".join(parts) if parts else f"{kr_plain(nav)}")
            report.push(title, short, site_url, important=bool(broken))
            report.send(short, full, f"AI-styrelsen {a.date}: {kr_plain(nav)}")
        else:
            log.info("Inga förändringar – ingen notis idag.")
    print(short)


def kr_plain(x: float) -> str:
    return f"{x:,.0f} kr".replace(",", " ")


if __name__ == "__main__":
    main()
