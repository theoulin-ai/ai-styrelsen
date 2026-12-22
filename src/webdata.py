"""Datafiler för den nya webbsidan (docs/next/, design av GPT) – docs/data/.

Kontrakt: schema 1.0.0 enligt GPT:s TEKNIK.md (samarbetsprotokollet avsnitt 14).
All räkning sker här, i testad Python. Webbläsaren visar bara siffrorna.

    docs/data/manifest.json          skrivs sist: version, id, börsdatum, SHA-256 per fil
    docs/data/overview.json          startsidan: nyckeltal, kurva sedan start, fördelning, risk, drift
    docs/data/trades.json            alla bokförda affärer
    docs/data/board.json             mötesregister (etapp 2)
    docs/data/meetings/DATUM.json    ett protokoll per mötesdag, ordagrant
    docs/data/decisions.json         beslut med id, bokförd affär och utfall
    docs/data/memory.json            lärdomsbok, dagbok, arkiv, revisioner, teman (etapp 3)
    docs/data/system.json            kostnadssteg, ramar, avgifter, policy, kostnadslogg
    docs/data/experiment.json        Claude och GPT – "unavailable" tills piloten har data
    docs/data/instruments/T.json     kursgraf, position, tes, nyckeltal och analys per ticker

Får aldrig stoppa ett möte: anropas från site.render() inom try/except.
Test utan nät:  python -m src.webdata --check   (bygger från state/ till en temporär katalog)
"""
from __future__ import annotations

import csv
import hashlib
import json
import logging
import math
import os
import re
import shutil
import statistics
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

from .universe import ENERGY_AND_BROAD, currency_of, region_of

log = logging.getLogger(__name__)
SCHEMA = "1.1.0"      # 1.1: möten, beslut, minne, system och experiment
STHLM = ZoneInfo("Europe/Stockholm")
TICKER_OK = re.compile(r"^[A-Z0-9.^=-]{1,32}$")   # samma regel som webbappen
MIN_N_RISK = 60          # börsdagar innan volatilitet och Sharpe visas (ungefär ett kvartal)
WEEKDAYS = ["mån", "tis", "ons", "tors", "fre", "lör", "sön"]
MONTHS = ["jan", "feb", "mars", "apr", "maj", "juni", "juli", "aug", "sep", "okt", "nov", "dec"]


# ---------------------------------------------------------------------------
# Hjälpare
# ---------------------------------------------------------------------------
def _num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _q(v, places: int = 8):
    """Avrunda först när värdet skrivs – alla differenser räknas på oavrundade tal."""
    return None if v is None else float(Decimal(repr(v)).quantize(Decimal(1).scaleb(-places)))


def _dumps(obj) -> bytes:
    return json.dumps(obj, ensure_ascii=False, allow_nan=False, separators=(",", ":"), default=str).encode()


def instrument_type(t: str, region: str | None, fund: dict | None) -> str:
    typ = ((fund or {}).get("typ") or "").lower()
    if region == "ETF" or typ.startswith("fond"):
        return "etf"
    if typ == "aktie":
        return "aktie"
    return "okänd"


# ---------------------------------------------------------------------------
# Kurva sedan start (portfölj + jämförelseindex), avkastning efter AI-kostnad
# ---------------------------------------------------------------------------
def _usdsek_by_date(pf, sd) -> list[tuple[str, float]]:
    """USD/SEK som faktiskt användes vid bokförda USD-affärer (minutdata). Reserv: positionernas senaste kurs."""
    pts = sorted((t["date"], float(t["fx"])) for t in (pf.trades if pf else sd.get("trades", []))
                 if t.get("currency") == "USD" and _num(t.get("fx")))
    if not pts:
        fx = [p.get("fx") for p in (sd.get("positions") or {}).values() if p.get("cur") == "USD" and _num(p.get("fx"))]
        if fx:
            pts = [(sd["meta"].get("data_date") or "0000-00-00", float(fx[-1]))]
    return pts


def _fx_at(pts, d: str):
    if not pts:
        return None
    before = [v for k, v in pts if k <= d]
    return before[-1] if before else pts[0][1]


def performance(sd: dict, rows: list[dict], pf) -> tuple[dict, dict]:
    """Punkter i andel sedan gemensam start. Varje historikrad behålls (två rader samma börsdag = två punkter).
    Bas = första raden (startvärdet), samma bas som bench_since i rapporten."""
    bench = [b["t"] for b in sd.get("bench", [])]
    if not rows:
        return {"unit": "fraction_since_start", "points": [], "n": 0, "date_count": 0}, {}
    first = rows[0]
    u0 = float(first["nav_sek"]) / float(first.get("units") or 1)
    base_b = {t: _num(first.get(t)) for t in bench}

    # AI-kostnad: varje körnings kostnad (cost_log) räknas om till SEK med USD/SEK för dagen
    fxp = _usdsek_by_date(pf, sd)
    costs = sorted((c["date"], float(c["usd"])) for c in (pf.cost_log if pf else []) if _num(c.get("usd")))
    have_costs = bool(costs) and bool(fxp)

    def cum_cost_sek(run: str) -> float:
        return sum(usd * _fx_at(fxp, d) for d, usd in costs if d <= run)

    points = []
    for r in rows:
        units = float(r.get("units") or 1)
        nav_sek = float(r["nav_sek"])
        v = {"nav": _q(nav_sek / units / u0 - 1)}
        for t in bench:
            lvl, b0 = _num(r.get(t)), base_b.get(t)
            v[t] = _q(lvl / b0 - 1) if lvl and b0 else None
        if have_costs:
            v["nav_after_ai"] = _q((nav_sek - cum_cost_sek(r["date"])) / units / u0 - 1)
        points.append({"d": r["data_date"], "run": r["date"], "v": v})
    last = points[-1]["v"]

    perf = {"unit": "fraction_since_start", "points": points, "n": len(points),
            "date_count": len({p["d"] for p in points})}

    # Riskmått på en observation per börsdag (sista raden för dagen), andelsvärde
    by_day: dict[str, float] = {}
    for r in rows:
        by_day[r["data_date"]] = float(r["nav_sek"]) / float(r.get("units") or 1)
    navs = [by_day[d] for d in sorted(by_day)]
    rets = [navs[i] / navs[i - 1] - 1 for i in range(1, len(navs))]
    peak, mdd = navs[0], 0.0
    for x in navs:
        peak = max(peak, x)
        mdd = min(mdd, x / peak - 1)
    enough = len(rets) >= MIN_N_RISK
    vol = statistics.stdev(rets) * math.sqrt(252) if len(rets) > 1 else None
    sharpe = (statistics.mean(rets) * 252 / vol) if vol else None
    method = "Dagliga förändringar i andelsvärdet, en observation per börsdag"
    metrics = {
        "volatility": {"value": _q(vol, 6) if enough else None, "n": len(rets), "tillräckligt": enough,
                       "min_n": MIN_N_RISK, "window": "sedan start",
                       "method": method + ", standardavvikelse × √252."},
        "sharpe": {"value": _q(sharpe, 4) if enough else None, "n": len(rets), "tillräckligt": enough,
                   "min_n": MIN_N_RISK, "window": "sedan start",
                   "method": method + ", årlig medelavkastning / årlig volatilitet. Riskfri ränta 0 % (förenkling)."},
        # Största nedgång är ett faktiskt utfall, ingen skattning – visas från två observationer
        "drawdown": {"value": _q(mdd, 6) if len(navs) > 1 else None, "n": len(navs),
                     "tillräckligt": len(navs) > 1, "min_n": 2, "window": "sedan start",
                     "method": "Största fall från högsta andelsvärde, stängningskurser per börsdag."},
        "excess_acwi_pp": _q((last["nav"] - last["ACWI"]) * 100, 2) if last.get("ACWI") is not None else None,
        "after_ai_cost_ret": last.get("nav_after_ai"),
        "after_ai_cost_method": ("Kontrafaktiskt: andelsvärdet om varje körnings AI-kostnad hade dragits från "
                                 "kassan, omräknad till SEK med USD/SEK vid närmast föregående bokförda USD-affär. "
                                 "Portföljens verkliga kassa belastas inte.") if have_costs else None,
        "ai_cost_sek": _q(cum_cost_sek(rows[-1]["date"]), 2) if have_costs else None,
    }
    return perf, metrics


# ---------------------------------------------------------------------------
# Innehav – alltid i takt med kassan och portföljvärdet
# ---------------------------------------------------------------------------
def current_holdings(sd: dict, pf) -> list[dict]:
    """sida.json:s innehav om de stämmer med portföljen. Annars (t.ex. vaktdag efter bokförda affärer)
    byggs de om ur positionerna: antal × senaste kurs × valutakurs, samma räkning som Portfolio.value_of."""
    old = {h["t"]: h for h in sd.get("holdings", [])}
    if pf is None:
        return sd.get("holdings", [])
    nav, cash = float(sd["kpi"]["nav"]), float(sd["kpi"]["cash"])
    if set(old) == set(pf.positions) and abs(sum(float(h["v"]) for h in old.values()) + cash - nav) < 2:
        return sd["holdings"]
    pos, charts, out = sd.get("positions") or {}, sd.get("charts") or {}, []
    for t, p in pf.positions.items():
        d, o = pos.get(t) or {}, old.get(t, {})
        last, fx = _num(d.get("last")), _num(d.get("fx")) or (1.0 if currency_of(t) == "SEK" else None)
        if last is None or fx is None:
            raise ValueError(f"Kurs eller valutakurs saknas för {t} – hellre ingen export än fel siffror")
        v = p["shares"] * last * fx
        dv = (charts.get(t) or {}).get("dv") or []
        out.append({"t": t, "region": o.get("region") or ("ETF" if t in ENERGY_AND_BROAD or ((sd.get("fund") or {}).get(t) or {}).get("typ", "").startswith("fond") else region_of(t)),
                    "w": _q(v / nav, 4), "v": round(v), "pnl": _q(v / p["cost_sek"] - 1, 4),
                    "d1": _q(dv[-1] / dv[-2] - 1, 4) if len(dv) > 1 else None,
                    "m1": _q(dv[-1] / dv[-22] - 1, 4) if len(dv) > 22 else None,
                    "spark": dv[-90:], "thesis": (pf.theses or {}).get(t, {}),
                    "signal": o.get("signal"), "note": o.get("note")})
    return sorted(out, key=lambda h: -h["v"])


# ---------------------------------------------------------------------------
# Fördelning
# ---------------------------------------------------------------------------
GROUPS = [  # stabil ordning ⇒ samma färg för samma grupp
    ("etf_usd", "ETF:er i USD"), ("stock_us", "Aktier USA"), ("stock_se", "Aktier Sverige"),
    ("stock_eu", "Aktier Europa"), ("etf_sek", "ETF:er i SEK"), ("etf_eur", "ETF:er i EUR"), ("cash", "Kassa"),
]


def allocation(sd: dict, types: dict) -> list[dict]:
    nav = float(sd["kpi"]["nav"])
    bucket: dict[str, list] = {k: [] for k, _ in GROUPS}
    for h in sd["holdings"]:
        cur = currency_of(h["t"])
        kind = "etf" if types.get(h["t"]) == "etf" else "stock"
        key = {("etf", "USD"): "etf_usd", ("etf", "SEK"): "etf_sek", ("etf", "EUR"): "etf_eur",
               ("stock", "USD"): "stock_us", ("stock", "SEK"): "stock_se", ("stock", "EUR"): "stock_eu"}[(kind, cur)]
        bucket[key].append(h)
    out = []
    for key, label in GROUPS:
        if key == "cash":
            v = float(sd["kpi"]["cash"])
            out.append({"id": "cash", "label": label, "tickers": [], "w": _q(v / nav, 6), "v": round(v, 2)})
        elif bucket[key]:
            v = sum(float(h["v"]) for h in bucket[key])
            out.append({"id": key, "label": label, "tickers": [h["t"] for h in bucket[key]],
                        "w": _q(v / nav, 6), "v": round(v, 2)})
    return out


# ---------------------------------------------------------------------------
# Drift
# ---------------------------------------------------------------------------
def _sv_date(d: date) -> str:
    return f"{WEEKDAYS[d.weekday()]} {d.day} {MONTHS[d.month - 1]}"


def status(sd: dict, now: datetime) -> dict:
    meetings = sd.get("meetings") or []
    last = meetings[-1]["date"] if meetings else None
    today = date.fromisoformat(sd["meta"].get("date") or now.date().isoformat())
    every_day = (sd.get("tier") or {}).get("meetings") == "daglig"
    d = today + timedelta(days=1)
    while d.weekday() not in ((1, 2, 3, 4, 5) if every_day else (1, 4)):
        d += timedelta(days=1)
    vakt = sd.get("vakt") or {}
    return {
        "last_meeting": last,
        "next_meeting": f"{_sv_date(d)} · ca 05–06 (planerat)",
        "run_status": sd["meta"].get("updated") or (f"Möte genomfört {_sv_date(date.fromisoformat(last))}" if last else None),
        "last_success_at": now.isoformat(timespec="seconds"),
        "last_attempt_at": now.isoformat(timespec="seconds"),
        "tier": (sd.get("tier") or {}).get("name"),
        "mode": vakt.get("typ"),
        "credit_as_of": sd["meta"].get("date"),
    }


# ---------------------------------------------------------------------------
# Etapp 2 och 3: möten, beslut, minne, system
# ---------------------------------------------------------------------------
ROLES = ("spanare", "analyst", "sentiment", "bull", "bear", "risk", "chair")
SIDES = {"buy": "köp", "sell": "sälj"}


def _read(p: Path, default):
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return default


def board_files(sd: dict, pf, trades: list[dict], base: Path) -> dict[str, dict]:
    """Protokoll och beslut återges ordagrant. Saknas en uppgift blir den null – aldrig en gissning."""
    raw = _read(base / "state/meetings.json", [])
    offset = max(int(sd["meta"].get("meeting") or 0) - len(raw), 0)      # filen behåller de senaste 120 mötena
    meets = {m["date"]: (offset + i, m) for i, m in enumerate(raw, 1)}    # ett protokoll per dag, senaste gäller
    names, facit = sd.get("names") or {}, sd.get("facit") or {}
    # Utfallen räknas vid mötet. På vaktdagar är kursdagen nyare än facit – därför ett eget datum.
    outcome_date = raw[-1]["data_date"] if raw else None

    # Beslut: id = mötesdag + löpnummer. Loggen skrivs bara på, så ett id ändras aldrig.
    items, per_day, used = [], {}, set()
    for d in pf.decision_log:
        if d.get("action") not in ("buy", "sell", "hold"):               # spärrade förslag står i protokollet
            continue
        per_day[d["date"]] = per_day.get(d["date"], 0) + 1
        if d["date"] not in meets:
            continue
        it = {**{k: d.get(k) for k in ("date", "ticker", "action", "target_weight", "status")},
              "reason": d.get("reason") or "", "ticker": d.get("ticker") or "",
              "id": f"{d['date']}-{per_day[d['date']]}", "number": meets[d["date"]][0],
              "name": names.get(d.get("ticker"))}
        if str(d.get("status") or "").startswith("fylld"):
            hit = [t for t in trades if t["trade_id"] not in used and t["ticker"] == d["ticker"]
                   and t["side"] == d["action"] and t.get("reason") == d.get("reason")
                   and t.get("decided") in (None, d["date"])]
            if len(hit) == 1:
                t = hit[0]
                used.add(t["trade_id"])
                it["trade_id"] = t["trade_id"]
                same = [x for x in trades if (x["date"], x["ticker"], x["side"]) == (t["date"], t["ticker"], t["side"])]
                out = [x for x in facit.get("affärer") or [] if x["ticker"] == t["ticker"]
                       and x["datum"] == t["date"] and x["affär"] == SIDES[t["side"]]]
                if len(out) == len(same) == 1:
                    it["outcome"] = {k: v for k, v in out[0].items() if k not in ("skäl", "modeller_vid_köp")}
        items.append(it)

    files, index = {}, []
    for day, (nr, m) in sorted(meets.items()):
        lg = _read(base / "logs" / f"{day}.json", {})
        mins = lg.get("minutes") or {}
        models: dict = {}
        for c in lg.get("calls") or []:
            if c.get("roll") in ROLES:
                models[c["roll"]] = c.get("modell")
        mine = [i for i in items if i["date"] == day]
        scout = m.get("spanare") if (m.get("spanare") or {}).get("läge") else None
        head = {"number": nr, "date": day, "market_date": m.get("data_date"), "cost": m.get("cost"), "models": models,
                "type": (m.get("möte") or {}).get("typ"), "has_scout": bool(scout), "decisions": [i["id"] for i in mine]}
        index.append(head)
        before = (lg.get("memory_before") or {}).get("investeringsteser") or {}
        after = (mins.get("chair") or {}).get("theses") or {}
        notes = [[t, b.get("signal"), b["text"]] for t, b in (mins.get("analyst") or {}).items()
                 if isinstance(b, dict) and b.get("text")] or (m.get("analyst") or {}).get("notes") or []
        files[f"meetings/{day}.json"] = {
            "meeting": head, "notes": notes, "counts": (m.get("analyst") or {}).get("counts"),
            **{k: m.get(k) for k in ("sentiment", "bull", "bear", "risk")}, "chair": m.get("chair") or {},
            "scout": scout, "stances": mins.get("spanarens_förslag"), "rejected": m.get("rejected") or [],
            "theses": {i["ticker"]: {"before": before.get(i["ticker"]), "at_meeting": after.get(i["ticker"])}
                       for i in mine if i["ticker"]}}
    files["board.json"] = {"meetings": index, "revision_date": (sd.get("audit") or {}).get("date"),
                           "stage": (sd.get("tier") or {}).get("name")}
    files["decisions.json"] = {"items": items, "reliability": facit.get("tillförlitlighet"),
                               "outcome_date": outcome_date}

    cfg = yaml.safe_load((Path(__file__).resolve().parent.parent / "config.yaml").read_text())
    usage = _read(base / "logs" / f"{pf.audits[-1]['date']}-revisor.json", {}).get("usage") if pf.audits else None
    files["memory.json"] = {
        "lessons": pf.lessons, "book": pf.lesson_book, "history": pf.lesson_book_history,
        "archive": pf.lesson_archive, "audits": pf.audits, "themes": pf.themes, "qa": pf.owner_qa,
        "reviewer": next(iter(usage)) if usage and len(usage) == 1 else None, "evidence": cfg.get("lessons")}
    files["system.json"] = {
        "tier": sd.get("tier") or {}, "rules": cfg["rules"], "policy": pf.policy, "policies": pf.policy_history,
        "vakt": sd.get("vakt"), "costs": pf.cost_log, "universe": sd["meta"].get("universe_n"),
        "candidates": sd["meta"].get("cand_n"), "fees": cfg.get("costs"),
        "execution": {k: (cfg.get("execution") or {}).get(k) for k in ("delay_minutes", "window_minutes")}}
    files["experiment.json"] = {"status": "unavailable", **dict.fromkeys(
        ("period", "manager", "reviewer", "disagreements", "forecasts", "reservations", "series"))}
    return files


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------
def build(sd: dict, pf, history_rows: list[dict], now: datetime | None = None,
          base: Path | None = None) -> dict[str, dict]:
    """Returnerar {sökväg: objekt utan versionsstämpel}."""
    now = now or datetime.now(STHLM)
    sd = {**sd, "holdings": current_holdings(sd, pf)}
    fund, names = sd.get("fund") or {}, sd.get("names") or {}
    regions = {h["t"]: h.get("region") for h in sd.get("holdings", [])}
    cands = {c["t"]: c for c in sd.get("candidates", [])}
    holds = {h["t"]: h for h in sd.get("holdings", [])}
    charts = sd.get("charts") or {}

    tickers = sorted({t for t in set(charts) | set(holds) if TICKER_OK.match(t)})
    types = {t: instrument_type(t, regions.get(t) or (cands.get(t) or {}).get("region"), fund.get(t)) for t in tickers}
    perf, metrics = performance(sd, history_rows, pf)

    holdings = []
    for h in sd.get("holdings", []):
        t = h["t"]
        holdings.append({**{k: v for k, v in h.items() if k not in ("thesis", "note")},
                         "name": names.get(t) or t, "position": (sd.get("positions") or {}).get(t),
                         "thesis_status": (h.get("thesis") or {}).get("status"),
                         "instrument_type": types.get(t, "okänd")})
    m = (sd.get("meetings") or [{}])[-1]
    overview = {k: sd.get(k) for k in ("meta", "kpi", "bench", "bench_since", "history", "pending", "market",
                                       "sentiment", "rules", "deposits", "deposit_plan")}
    overview.update(
        holdings=holdings, allocation=allocation(sd, types), metrics=metrics, performance=perf,
        instruments={t: names.get(t) or t for t in tickers},
        instrument_types=types,
        status=status(sd, now),
        latest={"date": m.get("date"), "number": sd["meta"].get("meeting"),
                "summary": (m.get("chair") or {}).get("summary"), "next": (m.get("chair") or {}).get("next")},
    )

    all_trades = pf.trades if pf else sd.get("trades", [])
    trades = [{**t, "trade_id": f"T{i + 1:04d}",
               "market": {"SEK": "Stockholm", "USD": "New York", "EUR": "Euro-börs"}.get(t.get("currency"))}
              for i, t in enumerate(all_trades)]
    files = {"overview.json": overview, "trades.json": {"trades": trades, "partial": pf is None}}

    theses = (pf.theses if pf else {}) or {}
    for t in tickers:
        h, c = holds.get(t, {}), cands.get(t)
        files[f"instruments/{t}.json"] = {
            "ticker": t, "name": names.get(t) or t, "instrument_type": types[t],
            "position": (sd.get("positions") or {}).get(t), "charts": charts.get(t),
            "fund": fund.get(t), "analys": (sd.get("analys") or {}).get(t),
            "thesis": theses.get(t) or h.get("thesis") or None,
            "note": h.get("note") or (c or {}).get("note"), "signal": h.get("signal") or (c or {}).get("signal"),
            "candidate": c,
        }
    if pf and base:
        try:
            files.update(board_files(sd, pf, trades, base))
        except Exception:  # noqa: BLE001
            log.exception("Möten, beslut och minne kunde inte exporteras – övriga sidor påverkas inte")
    return files


def write(sd: dict, pf, history_rows: list[dict], out: Path, now: datetime | None = None,
          base: Path | None = None) -> dict:
    """Skriver alla filer till en ny katalog och byter sedan ut docs/data i ett steg. Manifestet skrivs sist."""
    now = now or datetime.now(STHLM)
    files = build(sd, pf, history_rows, now, base)
    data_date = sd["meta"]["data_date"]
    snap = hashlib.sha256(b"".join(_dumps({k: files[k]}) for k in sorted(files))).hexdigest()[:16]
    stamp = {"schema_version": SCHEMA, "snapshot_id": f"{data_date}-{snap}", "data_date": data_date}

    tmp = out.with_name(out.name + ".ny")
    if tmp.exists():
        shutil.rmtree(tmp)
    digests = {}
    for path, obj in files.items():
        raw = _dumps({**stamp, **obj})
        p = tmp / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(raw)
        digests[path] = hashlib.sha256(raw).hexdigest()
    manifest = {**stamp, "fixture": False, "genererad": now.isoformat(timespec="seconds"),
                "källa": os.getenv("GITHUB_SHA"), "files": digests}
    (tmp / "manifest.json").write_bytes(_dumps(manifest))
    if out.exists():
        shutil.rmtree(out)
    os.replace(tmp, out)
    return manifest


def read_history(base: Path) -> list[dict]:
    p = base / "state/history.csv"
    return list(csv.DictReader(p.open())) if p.exists() else []


# ---------------------------------------------------------------------------
# Kontroll (offline): bygg från state/ och verifiera invarianter
# ---------------------------------------------------------------------------
def check(base: Path, out: Path) -> None:
    from .portfolio import Portfolio
    sd = json.loads((base / "state/sida.json").read_text())
    pf = Portfolio.load_or_new(base / "state/portfolio.json", 60000, "")
    rows = read_history(base)
    man = write(sd, pf, rows, out, base=base)
    files = {k: json.loads((out / k).read_bytes()) for k in man["files"]}
    for k, digest in man["files"].items():
        assert hashlib.sha256((out / k).read_bytes()).hexdigest() == digest, k
        for f in ("schema_version", "snapshot_id", "data_date"):
            assert files[k][f] == man[f], (k, f)
    ov = files["overview.json"]
    pts = ov["performance"]["points"]
    assert len(pts) == len(rows) and all(v == 0 for k, v in pts[0]["v"].items() if k != "nav_after_ai")
    if "bokförda" not in str(sd["meta"].get("updated")):   # efter kvällsbokföring har avgifter dragits, kurvan väntar
        assert abs(pts[-1]["v"]["nav"] - sd["kpi"]["ret"]) < 1e-4, (pts[-1]["v"]["nav"], sd["kpi"]["ret"])
    for b, ret in zip(sd["bench"], sd["bench_since"]):
        if ret is not None:
            assert abs(pts[-1]["v"][b["t"]] - ret) < 6e-5, (b, pts[-1]["v"][b["t"]], ret)
    al = ov["allocation"]
    assert abs(sum(a["w"] for a in al) - 1) < 1e-3 and abs(sum(a["v"] for a in al) - sd["kpi"]["nav"]) < len(pf.positions) + 1   # avrundat per innehav
    assert sorted(t for a in al for t in a["tickers"]) == sorted(pf.positions)
    assert len(files["trades.json"]["trades"]) == len(pf.trades)
    assert all(f"instruments/{t}.json" in man["files"] for t in ov["instruments"])
    assert all(f"instruments/{h['t']}.json" in man["files"] for h in ov["holdings"])
    bd, dc = files["board.json"]["meetings"], files["decisions.json"]["items"]
    assert len({i["id"] for i in dc}) == len(dc) and [m["date"] for m in bd] == sorted({m["date"] for m in bd})
    assert {i["id"] for i in dc} == {i for m in bd for i in m["decisions"]}
    tid = {t["trade_id"]: t for t in files["trades.json"]["trades"]}
    for i in dc:
        if i.get("trade_id"):
            assert (tid[i["trade_id"]]["ticker"], tid[i["trade_id"]]["side"]) == (i["ticker"], i["action"]), i["id"]
        assert not i.get("outcome") or i["outcome"]["datum"] == tid[i["trade_id"]]["date"], i["id"]
    for m in bd:
        assert files[f"meetings/{m['date']}.json"]["meeting"] == m
    print(f"{len(bd)} möten, {len(dc)} beslut, {sum('trade_id' in i for i in dc)} med affär av {len(tid)}, "
          f"{sum('outcome' in i for i in dc)} med utfall, {len(files['memory.json']['book'])} regler")
    mt = ov["metrics"]
    if mt["after_ai_cost_ret"] is not None:
        assert mt["after_ai_cost_ret"] < pts[-1]["v"]["nav"]
    blob = b"".join((out / k).read_bytes() for k in man["files"]).lower()
    assert b"sk-ant" not in blob and b"api_key" not in blob and b"ntfy_topic" not in blob
    print(f"OK {man['snapshot_id']}: {len(man['files'])} filer, {len(pts)} punkter, "
          f"mot ACWI {mt['excess_acwi_pp']} pe, efter AI-kostnad {mt['after_ai_cost_ret']}, "
          f"största nedgång {mt['drawdown']['value']}, n={mt['volatility']['n']}")


if __name__ == "__main__":
    import argparse
    import tempfile
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    out = Path(a.out) if a.out else Path(tempfile.mkdtemp()) / "data"
    check(Path(a.root), out)
