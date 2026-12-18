"""Kostnadsstyrning: AI:n får kosta högst en viss andel av portföljvärdet per år.

- Steg väljs efter portföljvärdet: gräns = beräknad årskostnad för steget / budget_pct.
  Steg 1 körs alltid (lärandet ska aldrig stängas av).
- Uppskattningarna kalibreras mot den verkliga kostnaden när det finns tillräckligt med data.
- Steget byts först när målet legat stabilt i hysteresis_days körningar (inget fladder).
- Mötestakt: steg med 'tis_fre' håller ordinarie möte tisdag och fredag; övriga börsdagar
  kör vakten (kod) och spanaren, som kan kalla till extramöte inom en kvot per vecka.
- API-saldo: ägaren skriver in saldot i config; koden drar av varje körnings kostnad och varnar.
"""
from __future__ import annotations

from datetime import date as Date, timedelta

ROLES = ("analyst", "sentiment", "bull", "bear", "risk", "chair", "scout")


def _d(s: str) -> Date:
    return Date.fromisoformat(s[:10])


# ---------- kostnad ----------
def seed_from_history(pf, history: list[dict]) -> None:
    """Första gången: kostnaderna från state/history.csv, så att saldovakten har underlag direkt."""
    if not pf.cost_log:
        pf.cost_log = [{"date": r["date"], "usd": float(r.get("cost_usd") or 0), "typ": "historik", "steg": None}
                       for r in history if float(r.get("cost_usd") or 0) > 0][-60:]


def log_cost(pf, date: str, usd: float, typ: str) -> None:
    if usd and usd > 0:
        pf.cost_log.append({"date": date, "usd": round(usd, 4), "typ": typ,
                            "steg": pf.tier})
        pf.cost_log = pf.cost_log[-400:]


def calibration(pf, cfg: dict, today: str) -> float:
    """Verklig kostnad / uppskattad, för det steg som körts mest de senaste 30 dagarna (minst 20 dagar data)."""
    tiers = cfg["cost_control"]["tiers"]
    since = str(_d(today) - timedelta(days=30))
    real = [r for r in pf.cost_log if r.get("typ") != "historik"]
    rows = [r for r in real if r["date"] > since]
    if not rows or (_d(today) - _d(min(r["date"] for r in real))).days < 20:
        return 1.0
    steg = max({r["steg"] for r in rows}, key=lambda s: sum(1 for r in rows if r["steg"] == s))
    usd = sum(r["usd"] for r in rows if r["steg"] == steg)
    est = tiers[min(steg, len(tiers) - 1)]["cost_kr_per_year"] * 30 / 365
    usdsek = cfg.get("_usdsek") or 10.5
    return max(0.5, min(2.0, usd * usdsek / est)) if est else 1.0


def thresholds(pf, cfg: dict, today: str) -> list[float]:
    cc = cfg["cost_control"]
    k = calibration(pf, cfg, today)
    return [0.0] + [t["cost_kr_per_year"] * k / cc["budget_pct_per_year"] for t in cc["tiers"][1:]]


def select_tier(pf, cfg: dict, nav: float, today: str) -> tuple[int, str | None]:
    """Returnerar (steg att använda idag, ändringstext eller None). Uppdaterar pf."""
    cc = cfg["cost_control"]
    th = thresholds(pf, cfg, today)
    cur = min(pf.tier, len(th) - 1)
    target = max(i for i, g in enumerate(th) if nav >= g)
    if target < cur and nav >= 0.9 * th[cur]:   # ned först 10 % under gränsen
        target = cur
    if target == cur:
        pf.tier_streak = {}
        return cur, None
    st = pf.tier_streak if pf.tier_streak.get("target") == target else {"target": target, "days": 0}
    st["days"] += 1
    pf.tier_streak = st
    if st["days"] < cc.get("hysteresis_days", 5):
        return cur, None
    name_from, name_to = cc["tiers"][cur]["name"], cc["tiers"][target]["name"]
    why = (f"Portföljvärdet {nav:,.0f} kr har legat {'över' if target > cur else 'under'} gränsen "
           f"{th[max(target, cur)]:,.0f} kr i {st['days']} körningar.").replace(",", " ")
    pf.tier_history.append({"date": today, "from": name_from, "to": name_to, "nav": round(nav), "skäl": why})
    pf.tier, pf.tier_streak = target, {}
    return target, f"{name_from} → {name_to}: {why}"


def models_for(cfg: dict, tier: int) -> dict:
    t = cfg["cost_control"]["tiers"][tier]
    names = cfg.get("model_names", {})
    out = {r: names.get(t["models"].get(r, "sonnet"), t["models"].get(r)) for r in ROLES}
    out["board"] = out["bull"]            # bakåtkompatibelt
    out["analyst_batch_size"] = cfg["models"].get("analyst_batch_size", 4)
    return out


# ---------- mötestakt ----------
def regular_due(pf, cfg: dict, tier: int, today: str) -> bool:
    """Ordinarie möte idag? 'daglig' = varje körning. 'tis_fre' = om inget fullt möte hållits sedan
    senaste tisdag/fredag (så att en helgdag inte gör att ett ordinarie möte uteblir)."""
    if cfg["cost_control"]["tiers"][tier]["meetings"] == "daglig":
        return True
    d = _d(today)
    slot = next(d - timedelta(days=i) for i in range(7) if (d - timedelta(days=i)).weekday() in (1, 4))
    return not pf.last_meeting_date or _d(pf.last_meeting_date) < slot


def next_regular(today: str) -> str:
    d = _d(today) + timedelta(days=1)
    while d.weekday() not in (1, 4):
        d += timedelta(days=1)
    return ["måndag", "tisdag", "onsdag", "torsdag", "fredag", "lördag", "söndag"][d.weekday()] + f" {d}"


def quota_left(pf, cfg: dict, source: str, today: str) -> int:
    d = _d(today)
    monday = d - timedelta(days=d.weekday())
    used = sum(1 for e in pf.extra_meetings if e["källa"] == source and _d(e["date"]) >= monday)
    return cfg["cost_control"].get("extra_meetings_per_week", {}).get(source, 0) - used


# ---------- vakten (kod) ----------
def watch(pf, md, cfg: dict, nav: float, history: list[dict], data_date: str) -> list[str]:
    """Händelser som motiverar ett extramöte. Bara sådant som syns i siffrorna."""
    import pandas as pd

    w = cfg["cost_control"].get("watch", {})
    out = []
    last = next((r for r in reversed(history) if r.get("date") == pf.last_meeting_date), None)
    since = last["data_date"] if last else None
    for t, th in pf.theses.items():
        if t not in pf.positions or t not in md.close:
            continue
        s = md.close[t].dropna()
        if len(s) < 2:
            continue
        p = float(s.iloc[-1])
        r1 = p / float(s.iloc[-2]) - 1
        if abs(r1) >= w.get("move_1d", 0.07):
            out.append(f"{t} rörde sig {r1:+.1%} senaste börsdagen")
        if since:
            s0 = s[s.index <= pd.Timestamp(since)]
            if len(s0):
                rs = p / float(s0.iloc[-1]) - 1
                if abs(rs) >= w.get("move_since_meeting", 0.10) and abs(r1) < w.get("move_1d", 0.07):
                    out.append(f"{t} har rört sig {rs:+.1%} sedan förra mötet")
        lvl = th.get("säljnivå")
        try:
            lvl = float(lvl) if lvl not in (None, "", "null") else None
        except (TypeError, ValueError):
            lvl = None
        if lvl and p <= lvl:
            out.append(f"{t} har nått säljnivån {lvl:g} (kurs {p:g})")
        nr = str(th.get("nästa_rapport") or "")[:10]
        if since and len(nr) == 10 and since < nr <= data_date:
            out.append(f"{t} har lämnat rapport ({nr})")
    if last and float(last.get("nav_sek") or 0):
        u0, u1 = float(last.get("units") or 0), pf.units
        prev = float(last["nav_sek"]) / u0 * u1 if u0 else float(last["nav_sek"])
        ch = nav / prev - 1
        if ch <= -w.get("portfolio_drop", 0.05):
            out.append(f"Portföljen har fallit {ch:.1%} sedan förra mötet")
    return out


# ---------- API-saldo ----------
def credit(pf, cfg: dict, today: str) -> dict | None:
    c = cfg.get("api_credit") or {}
    if c.get("usd") is None or not c.get("as_of"):
        return None
    spent = sum(r["usd"] for r in pf.cost_log if r["date"] > str(c["as_of"]))
    left = float(c["usd"]) - spent
    since = str(_d(today) - timedelta(days=14))
    recent = [r for r in pf.cost_log if r["date"] > since]
    span = min(14, (_d(today) - _d(min(r["date"] for r in recent))).days + 1) if recent else 0
    per_day = sum(r["usd"] for r in recent) / span if span else None
    days = left / per_day if per_day else None
    return {"usd": round(left, 2), "per_dag": round(per_day, 3) if per_day else None,
            "dagar": int(days) if days is not None else None,
            "varna": (days is not None and days < c.get("warn_days", 14)) or left < 2}
