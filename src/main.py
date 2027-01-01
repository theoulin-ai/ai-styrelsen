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

from . import analysis, board, costctl, data, document, execution, fundcache, learning, report, screen, site, world
from .portfolio import Portfolio
from .universe import build_universe, currency_of, region_of, EUROPE, SWEDEN, ENERGY_AND_BROAD, US_FALLBACK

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
    pf = Portfolio.load_or_new(state_p, cfg["portfolio"]["start_capital_sek"], a.date)
    tiers = cfg["cost_control"]["tiers"]
    europe = tiers[min(pf.tier, len(tiers) - 1)].get("euro_screening", False)
    regions = ({t: "US" for t in US_FALLBACK} | {t: "ETF" for t in ENERGY_AND_BROAD} | {t: "SE" for t in SWEDEN}
               | ({t: "EU" for t in EUROPE[:10]} if europe else {})
               if a.offline else build_universe(europe=europe))
    bench_t = [b["ticker"] for b in cfg["benchmarks"]]
    extra = (list(cfg["market_overview"]) + bench_t + ["USDSEK=X", "EURSEK=X"] + list(pf.positions)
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

    Portfolio.migrate_history(hist_p, pf.start_capital_sek)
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
    # allt som genomförts sedan förra mötet – även det som kvällskörningen bokförde (rapporteras på nästa möte)
    pf.unreported_fills += fills
    nav = pf.nav(md)

    # ---------- 2b. Ägarens månadsinsättning (köper andelar till dagens andelsvärde – ingen vinst) ----------
    deposits_now = []
    b0 = cfg["benchmarks"][0]
    for ym in pf.due_deposits(cfg.get("deposits") or {}, a.date):
        bp = md.last_price(b0["ticker"])
        bench_sek = bp * (pf.fx(md, "USD") if b0["currency"] == "USD" else 1) if bp else None
        d = pf.deposit(float(cfg["deposits"]["amount_sek"]), a.date, nav, round(bench_sek, 4) if bench_sek else None)
        deposits_now.append(d)
        nav = pf.nav(md)
        log.info("Insättning för %s: %.0f kr till andelsvärde %.2f", ym, d["amount_sek"], d["unit_value"])

    # ---------- 2c. Kostnadssteg: vilka modeller och vilken mötestakt kapitalet räcker till ----------
    costctl.seed_from_history(pf, history)
    cfg["_usdsek"] = md.last_price("USDSEK=X")
    tier, tier_change = costctl.select_tier(pf, cfg, nav, a.date)
    tier_name = tiers[tier]["name"]
    models = costctl.models_for(cfg, tier)
    if tier_change:
        log.info("Kostnadssteg ändrat: %s", tier_change)
    regular = costctl.regular_due(pf, cfg, tier, a.date)
    version = (os.getenv("GITHUB_SHA") or "lokal")[:7]   # kodversion – facit kan delas upp per version
    llm = board.LLM(cfg["prices_usd_per_mtok"], fake=a.fake_llm,
                    effort=cfg.get("model_effort"), fallback=cfg.get("model_fallback"))

    # ---------- 2d. Omvärldsspanaren (varje körning – på vaktdagar kan den kalla till extramöte) ----------
    scfg = cfg.get("spanaren") or {}
    scout, proposals, scout_notes, news_stats = {"läge": None, "teman": pf.themes, "förslag": []}, [], [], {}
    sp_quota = costctl.quota_left(pf, cfg, "spanaren", a.date)
    if scfg.get("enabled"):
        news, news_stats = world.headlines(scfg.get("feeds") or {}, scfg.get("max_headlines", 90), offline=a.offline)
        hnews = {} if a.offline else {t: data.headlines(t, 4) for t in pf.positions}
        today_txt = ("ordinarie möte – kalla_möte behövs inte" if regular else
                     f"vaktdag – inget ordinarie möte (nästa: {costctl.next_regular(a.date)}). "
                     f"Du kan kalla till extramöte: {max(sp_quota, 0)} kvar av kvoten denna vecka.")
        scout = board.run_scout(llm, models["scout"], news, pf.themes, list(pf.positions),
                                [w["ticker"] for w in pf.watch], a.date,
                                test_tickers=sorted(t for t, rg in regions.items() if rg == "US")[:2],
                                holding_news=hnews, today=today_txt)
        proposals, scout_notes = world.clean_proposals(scout.get("förslag"), scfg.get("max_proposals", 5))
        log.info("Spanaren föreslår: %s", ", ".join(p["ticker"] for p in proposals) or "inget")

    # ---------- 2e. Ordinarie möte, extramöte eller vaktdag? ----------
    meeting_kind = "ordinarie" if regular else None
    alerts, held_back = [], []
    if not regular:
        alerts = costctl.watch(pf, md, cfg, nav, history, data_date)
        call = scout.get("kalla_möte") if isinstance(scout.get("kalla_möte"), dict) else {}
        if alerts:
            if costctl.quota_left(pf, cfg, "vakt", a.date) > 0:
                meeting_kind = "extra – vakten: " + "; ".join(alerts)
                pf.extra_meetings.append({"date": a.date, "källa": "vakt", "skäl": "; ".join(alerts)})
            else:
                held_back.append("Vaktens kvot för veckan är slut: " + "; ".join(alerts))
        if meeting_kind is None and call.get("ja"):
            if sp_quota > 0:
                meeting_kind = "extra – spanaren: " + str(call.get("skäl") or "")
                pf.extra_meetings.append({"date": a.date, "källa": "spanaren", "skäl": str(call.get("skäl") or "")})
            else:
                held_back.append("Spanarens kvot för veckan är slut: " + str(call.get("skäl") or ""))
        pf.extra_meetings = pf.extra_meetings[-200:]
    if meeting_kind is None:
        return vakt_day(a, cfg, pf, md, base, hist_p, history, nav, data_date, llm, scout, alerts, held_back,
                        deposits_now, tier_change, tier_name, site_url, scfg)
    log.info("Möte idag: %s (%s)", meeting_kind, tier_name)
    fills_all = pf.unreported_fills
    pf.unreported_fills = []

    # Spanarens kandidater: hämta kurser (nynoterade och euro-bolag finns inte i universumet)
    new_t = [p["ticker"] for p in proposals if p["ticker"] not in md.close]
    if new_t:
        try:
            md2 = data.synthetic(new_t, end=a.date) if a.offline else data.download(new_t)
            cols = [c for c in md2.close.columns if c not in md.close]
            md = data.MarketData(close=md.close.join(md2.close[cols], how="left"),
                                 volume=md.volume.join(md2.volume[cols], how="left"))
        except Exception as e:  # noqa: BLE001
            log.warning("Kurser för spanarens förslag gick inte att hämta: %s", e)
    for p in proposals:
        regions.setdefault(p["ticker"], region_of(p["ticker"]))

    # ---------- 3. Screening (kurs + bolagsdata för hela universumet) ----------
    sc = cfg["screening"]
    m = screen.metrics(md, list(regions), sc["min_history_days"])
    fc_path = base / "state/bolagsdata.json"
    fcache = fundcache.load(fc_path)
    fstats = {}
    if not a.offline:
        fcfg = cfg.get("fundamentals", {})
        stocks = [t for t in m.index if regions.get(t) in ("SE", "US", "EU")]
        fstats = fundcache.refresh(fcache, stocks, data_date, fcfg.get("max_age_days", 7),
                                   max_n=fcfg.get("max_per_meeting", 400),
                                   time_budget_s=fcfg.get("time_budget_s", 300))
        fundcache.save(fc_path, fcache)
    usdsek = md.last_price("USDSEK=X")
    fund = screen.fundamentals_frame(fcache, m.index, usdsek, data_date, md.last_price("EURSEK=X"))
    # Spanarens förslag kan vara nynoterade – räcker med 40 börsdagars kurshistorik
    sp_t = [p["ticker"] for p in proposals if p["ticker"] not in m.index]
    if sp_t:
        m_sp = screen.metrics(md, sp_t, 40)
        if len(m_sp):
            m = pd.concat([m, m_sp])
    for p in proposals:
        p["status"] = "med i underlaget" if p["ticker"] in m.index else "spärrad: kurshistorik saknas (under 40 börsdagar)"
    core = [t for t in sc.get("core_funds", []) if t in m.index]
    cands = screen.pick_candidates(m, regions, sc["candidates"], sc["min_swedish"],
                                   exclude=set(pf.positions) | {w["ticker"] for w in pf.watch} | set(core)
                                   | {p["ticker"] for p in proposals},
                                   fund=fund, lenses=sc.get("lenses"))
    log.info("%d instrument granskade (%d med bolagsdata), %d kandidater: %s", len(m), len(fund), len(cands),
             {k: int(v) for k, v in cands.why.value_counts().items()})

    # Nyheter och bolagsdata för alla som styrelsen granskar (kandidater, bevakning, innehav)
    scout_t = [p["ticker"] for p in proposals if p["ticker"] in m.index]
    review = list(dict.fromkeys(list(cands.index) + [w["ticker"] for w in pf.watch] + list(pf.positions) + core + scout_t))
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

    # Beprövade analysmodeller (Piotroski, Altman, Greenblatt, omvänd DCF, faktorrank) – räknas i kod
    try:
        amodels = analysis.run(review, md, m, fund, base / "state/analys.json", data_date, offline=a.offline)
    except Exception:  # noqa: BLE001
        log.exception("Analysmodellerna gick inte att räkna – mötet fortsätter utan dem")
        amodels = {}

    def row(t: str, extra_fields: dict) -> dict:
        d = {"ticker": t, "region": regions.get(t, "?"), "valuta": currency_of(t), **extra_fields}
        for k in METRIC_KEYS:
            d[k] = r(m.loc[t, k]) if t in m.index else None
        d.update(extra_data.get(t, {}))
        if amodels.get(t):
            d["analysmodeller"] = amodels[t]
        return d

    cand_table = [row(t, {"varför_vald": cands.loc[t, "why"]}) for t in cands.index]
    cand_table += [row(w["ticker"], {"varför_vald": f"bevakningslistan: {w.get('varför', '')}"})
                   for w in pf.watch if w["ticker"] in m.index and w["ticker"] not in pf.positions]
    # Spanaren gör en översiktlig analys av sina kandidater med siffrorna framför sig.
    # Bara de som håller presenteras för styrelsen – resten redovisas med skäl.
    to_review = [{**row(p["ticker"], {}), "tema": p["tema"], "spanarens_idé": p["varför"]}
                 for p in proposals if p["ticker"] in m.index and p["ticker"] not in pf.positions]
    verdict = board.review_scout(llm, models["scout"], to_review)
    presented = []
    for p in proposals:
        v = verdict.get(p["ticker"]) if isinstance(verdict.get(p["ticker"]), dict) else None
        if p["ticker"] in m.index and v is None and p["ticker"] not in pf.positions:
            p["status"] = "avstod: ingen granskning"
        elif v is not None and v.get("presentera") and len(presented) < 3:
            p["status"], p["presentation"] = "presenteras", v.get("presentation", "")
            presented.append(p)
        elif v is not None:
            p["status"] = "avstod: " + (v.get("skäl_att_avstå") or "höll inte vid granskning")
    have = {c["ticker"] for c in cand_table} | set(pf.positions)
    for p in presented:
        why = f"spanaren presenterar – {p['tema']}: {p['presentation']}"
        if p["ticker"] in pf.positions:
            continue
        if p["ticker"] in have:   # redan på bevakningslistan e.d. – lägg till spanarens skäl
            for c in cand_table:
                if c["ticker"] == p["ticker"]:
                    c["varför_vald"] += f" · {why}"
        else:
            cand_table.append(row(p["ticker"], {"varför_vald": why}))
    have = {c["ticker"] for c in cand_table} | set(pf.positions)
    cand_table += [row(t, {"varför_vald": "indexfond – alltid valbar"}) for t in core if t not in have]
    weights = pf.weights(md) if pf.positions else {}
    holdings = []
    for t, p in pf.positions.items():
        val = pf.value_of(t, md)
        holdings.append(row(t, {"vikt": r(weights[t], 3), "värde_sek": round(val),
                                "resultat": r(val / p["cost_sek"] - 1, 3)}))   # tesen står i styrelsens_minne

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
    vs_index = {"portföljen": r(pf.total_return(nav))}
    for b in cfg["benchmarks"]:
        p_now = md.last_price(b["ticker"])
        p_now = p_now * (fx_now if b["currency"] == "USD" else 1) if p_now else None
        p0 = float(first_row[b["ticker"]]) if first_row and first_row.get(b["ticker"]) not in (None, "") else None
        vs_index[b["name"]] = r(p_now / p0 - 1) if p_now and p0 else None

    learning.measure(pf.trades, md, cfg["benchmarks"][0]["ticker"], cfg.get("lessons"))
    facit = learning.facit(pf.trades, md, cfg["benchmarks"][0]["ticker"], set(sc.get("core_funds", [])))
    pf.lesson_book = learning.annotate(pf.lesson_book, pf.trades, a.date, cfg.get("lessons"))
    memory = {
        "ägarens_mål": cfg.get("goal"),
        "mötet_idag": {"typ": meeting_kind, "kostnadssteg": tier_name,
                       "mötestakt": ("ordinarie möte varje börsdag" if tiers[tier]["meetings"] == "daglig" else
                                     "ordinarie möte tisdag och fredag; övriga börsdagar bevakar vakten och "
                                     "spanaren och kan kalla till extramöte"),
                       "nästa_ordinarie": None if tiers[tier]["meetings"] == "daglig" else costctl.next_regular(a.date),
                       "obs": "Era beslut genomförs i dag. Vid tis/fre-takt kan det dröja till nästa ordinarie "
                              "möte innan ni ses igen – sätt säljnivåer så att vakten kan larma."},
        "sedan_start_i_sek": vs_index,
        "ägarens_frågor": owner_q or None,
        "tidigare_frågor_och_svar": pf.owner_qa[-5:],
        "portfölj": {"värde_sek": round(nav), "kontanter_sek": round(pf.cash_sek),
                     "kontantandel": r(pf.cash_sek / nav, 3), "antal_innehav": len(pf.positions),
                     "sedan_start": r(pf.total_return(nav)), "startdatum": pf.start_date,
                     "insatt_totalt_sek": round(pf.invested_sek()),
                     "möte_nr": pf.meetings + 1},
        "placeringspolicy": pf.policy,
        "investeringsteser": pf.theses,
        "bevakningslista": pf.watch,
        "att_följa_upp": pf.next_followup,
        "senaste_beslut": pf.decision_log[-15:],
        # Lärdomsboken = styrelsens samlade regler (följer med till varje möte, inget faller bort).
        # Är den tom byggs den av ALLA dagliga lärdomar sedan start.
        "ägarens_insättningar": {
            "regel": (f"Ägaren sätter in {cfg['deposits']['amount_sek']:.0f} kr i kassan den "
                      f"{cfg['deposits']['day_of_month']}:e varje månad (vid första mötet den dagen eller senare). "
                      "Avkastningen mäts med andelsvärde, som en fond, så insättningar räknas inte som vinst.")
            if (cfg.get("deposits") or {}).get("amount_sek") else "Inga insättningar planerade.",
            "insatt_idag_sek": sum(d["amount_sek"] for d in deposits_now) or None,
            "tidigare": pf.deposits[-12:],
        },
        "omvärld": {"läge": scout.get("läge"), "temabok": scout.get("teman") or pf.themes,
                    "kandidater": proposals, "spärrade_kandidater": scout_notes or None,
                    "obs": "Bara kandidater med status 'presenteras' har klarat spanarens egen granskning "
                           "och finns bland kandidaterna. Pröva dem som vanligt."},
        "lärdomsbok": learning.for_board(pf.lesson_book),
        "revisorns_senaste": ({k: pf.audits[-1].get(k) for k in ("date", "till_styrelsen", "mönster")}
                              if pf.audits else None),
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
    archive = {"dagliga_lärdomar": [{"datum": x["date"], "text": x["text"]} for x in pf.lessons],
               "strukna_regler": [{k: x.get(k) for k in ("regel", "typ", "sedan", "struken", "av")}
                                  for x in pf.lesson_archive]}
    minutes = board.run_board(llm, models, cand_table, holdings, memory, market, cfg["rules"], archive=archive)
    chair = minutes["chair"]
    minutes["spanare"] = {"läge": scout.get("läge"), "teman": scout.get("teman"), "förslag": proposals,
                          "spärrade": scout_notes, "nyhetskällor": news_stats}
    allowed = {c["ticker"] for c in cand_table} | set(pf.positions)
    approved, rejected = pf.validate(chair.get("decisions", []), md, cfg["rules"], allowed)
    new_t = {d["ticker"] for d in approved}
    pf.pending_orders = ([o for o in pf.pending_orders if o["ticker"] not in new_t]
                         + [{**d, "decided": a.date, "decided_at": now.isoformat(), "data_date": data_date, "nav_ref": round(nav, 2),
                             "plan": execution.plan_text(d["ticker"], ex.get("delay_minutes", 60)), "steg": tier_name,
                             "version": version, "modeller": analysis.snapshot(amodels.get(d["ticker"])),
                             # knyts till reglerna här, innan utfallet är känt (numren gäller boken mötet såg)
                             "regler": learning.tag_rules(pf.lesson_book, d.get("regler"))}
                            for d in approved])

    # ---------- 5. Styrelsens dokumentation ----------
    pf.meetings += 1
    pf.last_meeting_date = a.date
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
                                "status": "väntar", "steg": tier_name, "möte": meeting_kind, "version": version})
    for note in rejected:
        pf.decision_log.append({"date": a.date, "ticker": note.split(":")[0], "action": "spärrad",
                                "target_weight": None, "reason": note, "status": "spärrad",
                                "steg": tier_name, "möte": meeting_kind, "version": version})
    if not approved:
        pf.decision_log.append({"date": a.date, "ticker": "", "action": "hold", "target_weight": None,
                                "reason": chair.get("summary", ""), "status": "–",
                                "steg": tier_name, "möte": meeting_kind, "version": version})
    old_since = {w["ticker"]: w.get("sedan") for w in pf.watch}
    pf.watch = [{"ticker": w["ticker"], "varför": w.get("varför", ""), "sedan": old_since.get(w["ticker"], a.date)}
                for w in (chair.get("watch") or []) if isinstance(w, dict) and w.get("ticker") in m.index][:10]
    if chair.get("lesson"):
        pf.lessons.append({"date": a.date, "text": chair["lesson"]})
    max_l = cfg["rules"].get("max_lessons", learning.MAX_RULES)
    if not pf.lesson_book and chair.get("lärdomsbok"):          # första gången: hela boken byggs
        book = learning.apply_book([], chair["lärdomsbok"], a.date, max_l)
        if book:
            lb = chair["lärdomsbok"]
            learning.set_book(pf, book, a.date, "ordföranden",
                              (lb.get("ändring") if isinstance(lb, dict) else None) or "Boken byggd")
    else:                                                       # därefter: bara ändringar
        book, done_ch = learning.apply_changes(pf.lesson_book, chair.get("lärdomsbok_ändringar"), a.date, max_l)
        if book is not None:
            learning.set_book(pf, book, a.date, "ordföranden", "; ".join(done_ch))
    pf.lesson_book = learning.annotate(pf.lesson_book, pf.trades, a.date, cfg.get("lessons"))
    pf.next_followup = chair.get("next") or ""
    if scfg.get("enabled"):
        pf.themes = world.merge_themes(pf.themes, scout.get("teman"), a.date)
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

    pf.total_cost_usd = round(pf.total_cost_usd + llm.cost_usd(), 4)
    costctl.log_cost(pf, a.date, llm.cost_usd(), "möte")
    credit = costctl.credit(pf, cfg, a.date)
    prev_nav = Portfolio.adj_prev_nav(history[-1] if history else None, pf.units)
    new_row = {"date": a.date, "data_date": data_date, "nav_sek": round(nav, 2),
               "cash_sek": round(pf.cash_sek, 2), "cost_usd": round(llm.cost_usd(), 4),
               **{k: (round(v, 4) if v else "") for k, v in bench_now.items()},
               "units": round(pf.units, 6)}
    b0t = cfg["benchmarks"][0]["ticker"]
    shadow = {"insatt_sek": round(pf.invested_sek()), "index": cfg["benchmarks"][0]["name"],
              "samma_insättningar_i_index_sek": r(pf.shadow_bench_sek(
                  bench_now.get(b0t), float(first[b0t]) if first and first.get(b0t) not in (None, "") else bench_now.get(b0t)), 0)}
    hist_p.parent.mkdir(parents=True, exist_ok=True)
    write_header = not hist_p.exists()
    with hist_p.open("a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(new_row))
        if write_header:
            w.writeheader()
        w.writerow(new_row)

    pf.save(state_p)   # beslut och historik sparas först – kraschar rapporten körs inte mötet om (dubbel kostnad)
    full = ""
    try:
        # ---------- 7. Rapport, protokoll och levande dokument ----------
        minutes["möte"] = {"typ": meeting_kind, "steg": tier_name}
        full = report.build_full(date=a.date, data_date=data_date, nav=nav, start=pf.start_capital_sek, deposits_now=deposits_now,
                                 shadow=shadow,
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
        # (grafen räknar med andelsvärde – kolumnen units i history.csv)
        doc = document.build(pf, date=a.date, data_date=data_date, nav=nav, prev_nav=prev_nav, bench=bench_rep,
                             holdings=hold_rep, weights=weights, rules=cfg["rules"], reports_dir=base / "reports",
                             has_chart=has_chart, repo_url=repo_url, facit=facit, shadow=shadow)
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
                                meetings=meetings, repo_url=repo_url, facit=facit, shadow=shadow)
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
        sdata["tier"] = tier_info(cfg, pf, tier, a.date)
        sdata["analys"] = amodels
        sdata["kpi"]["credit"] = credit
        sdata["audit"] = pf.audits[-1] if pf.audits else None
        sdata["vakt"] = {"date": a.date, "typ": meeting_kind, "alerts": alerts, "held_back": held_back}
        site.render(sdata, base / "docs/index.html", pf=pf)
        # sparas så att kvällskörningen (src/fill.py) kan uppdatera sidan efter affärer utan nytt möte
        (base / "state/sida.json").write_text(json.dumps(sdata, ensure_ascii=False, default=str))
        (base / "docs/.nojekyll").write_text("")
    except Exception:  # noqa: BLE001
        log.exception("Rapport/sida/dokument gick inte att bygga – mötets beslut är ändå sparade")
    pf.save(state_p)

    short = report.build_short(date=a.date, nav=nav, ret=pf.total_return(nav), deposits_now=deposits_now, prev_nav=prev_nav,
                               bench=bench_rep, approved=approved, fills=fills_all, chair=chair, repo_url=repo_url, site_url=site_url)
    # Notis bara när något händer i portföljen (eller varje dag om notify: daily i config.yaml)
    done = [f for f in fills if f.get("status") == "fylld"]
    broken = [t for t, th in pf.theses.items() if th.get("status") == "bruten"]
    warn_credit = bool(credit and credit["varna"] and pf.credit_warned != a.date)
    changed = bool(done or approved or broken or chair.get("policy") or answered or deposits_now
                   or tier_change or warn_credit or meeting_kind != "ordinarie")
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
            if deposits_now:
                parts.append(f"insättning {kr_plain(sum(d['amount_sek'] for d in deposits_now))}")
            if meeting_kind != "ordinarie":
                parts.insert(0, "extramöte (" + meeting_kind.split(":")[0].replace("extra – ", "") + ")")
            if tier_change:
                parts.append(tier_change.split(":")[0])
                short += f"\n\n📶 Kostnadssteg: {tier_change}"
            if warn_credit:
                parts.append(f"fyll på API-saldot (~{credit['usd']:.2f} USD kvar)")
                short += f"\n\n⚠️ API-saldot: ca {credit['usd']:.2f} USD kvar, räcker ca {credit['dagar']} dagar. Fyll på i Console → Billing och skriv in nya saldot i config.yaml (api_credit)."
                pf.credit_warned = a.date
                pf.save(state_p)
            title = "AI-styrelsen: " + (", ".join(parts) if parts else f"{kr_plain(nav)}")
            report.push(title, short, site_url, important=bool(broken) or warn_credit)
            report.send(short, full, f"AI-styrelsen {a.date}: {kr_plain(nav)}")
        else:
            log.info("Inga förändringar – ingen notis idag.")
    print(short)


def tier_info(cfg: dict, pf: Portfolio, tier: int, today: str) -> dict:
    """För sidan: nuvarande steg, gränser och modeller."""
    th = costctl.thresholds(pf, cfg, today)
    tiers = cfg["cost_control"]["tiers"]
    return {"name": tiers[tier]["name"], "index": tier, "budget_pct": cfg["cost_control"]["budget_pct_per_year"],
            "meetings": tiers[tier]["meetings"], "models": tiers[tier]["models"],
            "steps": [{"name": t["name"], "from_sek": round(th[i]), "meetings": t["meetings"],
                       "euro": t.get("euro_screening", False), "models": t["models"],
                       "cost_kr_per_year": t["cost_kr_per_year"]} for i, t in enumerate(tiers)],
            "history": pf.tier_history[-10:], "extra": pf.extra_meetings[-20:]}


def vakt_day(a, cfg, pf, md, base, hist_p, history, nav, data_date, llm, scout, alerts, held_back,
             deposits_now, tier_change, tier_name, site_url, scfg) -> None:
    """Börsdag utan möte: spara spanarens temabok, kostnad, värdering och uppdatera sidan."""
    log.info("Vaktdag (%s): inget möte. Vakten: %s", tier_name, "; ".join(alerts) or "inget")
    state_p = base / "state/portfolio.json"
    if scfg.get("enabled"):
        pf.themes = world.merge_themes(pf.themes, scout.get("teman"), a.date)
    pf.total_cost_usd = round(pf.total_cost_usd + llm.cost_usd(), 4)
    costctl.log_cost(pf, a.date, llm.cost_usd(), "vaktdag")
    credit = costctl.credit(pf, cfg, a.date)
    fx = pf.fx(md, "USD")
    bench_now = {}
    for b in cfg["benchmarks"]:
        p = md.last_price(b["ticker"])
        bench_now[b["ticker"]] = p * (fx if b["currency"] == "USD" else 1) if p else None
    row = {"date": a.date, "data_date": data_date, "nav_sek": round(nav, 2), "cash_sek": round(pf.cash_sek, 2),
           "cost_usd": round(llm.cost_usd(), 4), **{k: (round(v, 4) if v else "") for k, v in bench_now.items()},
           "units": round(pf.units, 6)}
    with hist_p.open("a", newline="") as f:
        csv.DictWriter(f, fieldnames=list(row)).writerow(row)
    vakt = {"date": a.date, "typ": None, "alerts": alerts, "held_back": held_back,
            "spanaren": {"läge": scout.get("läge"), "kalla_möte": scout.get("kalla_möte")}}
    # webbsidan: nya kurser och vaktens rad (ingen ny styrelsediskussion)
    sida_p = base / "state/sida.json"
    if sida_p.exists():
        sd = json.loads(sida_p.read_text())
        first = history[0] if history else None
        prev = Portfolio.adj_prev_nav(history[-1] if history else None, pf.units)
        sd["kpi"].update({"nav": round(nav, 2), "prev": prev, "cash": round(pf.cash_sek, 2),
                          "ret": r(pf.total_return(nav)), "invested": round(pf.invested_sek(), 2),
                          "ai_cost": pf.total_cost_usd, "credit": credit})
        sd["bench_since"] = [r(bench_now[b["ticker"]] / float(first[b["ticker"]]) - 1)
                             if first and first.get(b["ticker"]) and bench_now.get(b["ticker"]) else None
                             for b in cfg["benchmarks"]]
        hrow = {"d": data_date, "nav": nav / pf.units,
                "b": {b["ticker"]: bench_now.get(b["ticker"]) for b in cfg["benchmarks"]}}
        sd["history"] = [h for h in sd.get("history", []) if h["d"] != data_date] + [hrow]
        sd["themes"], sd["deposits"] = pf.themes, pf.deposits
        sd["tier"] = tier_info(cfg, pf, pf.tier, a.date)
        sd["vakt"] = vakt
        sd["meta"]["updated"] = f"{a.date} – vaktdag ({tier_name})"
        site.enrich(sd, pf, md, offline=a.offline)
        try:   # innehaven i takt med kassan även på vaktdagar (affärer kan ha bokförts sedan mötet)
            from . import webdata
            sd["holdings"] = webdata.current_holdings(sd, pf)
        except Exception:  # noqa: BLE001
            log.exception("Innehaven kunde inte räknas om – sidan visar mötets innehav")
        site.render(sd, base / "docs/index.html", pf=pf)
        sida_p.write_text(json.dumps(sd, ensure_ascii=False, default=str))
    (base / "logs").mkdir(parents=True, exist_ok=True)
    (base / "logs" / f"{a.date}-vakt.json").write_text(json.dumps(
        {"date": a.date, "data_date": data_date, "steg": tier_name, "vakt": vakt, "spanaren": scout,
         "usage": llm.usage, "kostnad_usd": round(llm.cost_usd(), 4), "saldo": credit}, ensure_ascii=False, indent=1, default=str))
    warn_credit = bool(credit and credit["varna"] and pf.credit_warned != a.date)
    if warn_credit:
        pf.credit_warned = a.date
    pf.save(state_p)
    parts, lines = [], [f"🛡️ Vaktdag {a.date} · portfölj {kr_plain(nav)}"]
    if deposits_now:
        parts.append(f"insättning {kr_plain(sum(d['amount_sek'] for d in deposits_now))}")
        lines.append("💰 Insättningen ligger i kassan och placeras vid nästa möte.")
    if held_back:
        parts.append("kvoten för extramöten slut")
        lines += [f"⏸️ {h}" for h in held_back]
    if tier_change:
        parts.append(tier_change.split(":")[0])
        lines.append(f"📶 {tier_change}")
    if warn_credit:
        parts.append(f"fyll på API-saldot (~{credit['usd']:.2f} USD kvar)")
        lines.append(f"⚠️ API-saldot: ca {credit['usd']:.2f} USD kvar, räcker ca {credit['dagar']} dagar. "
                     "Fyll på i Console → Billing och skriv in nya saldot i config.yaml (api_credit).")
    print("\n".join(lines))
    if parts and not a.offline:
        report.push("AI-styrelsen: " + ", ".join(parts), "\n".join(lines), site_url, important=warn_credit)


def kr_plain(x: float) -> str:
    return f"{x:,.0f} kr".replace(",", " ")


if __name__ == "__main__":
    main()
