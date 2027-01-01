"""Pappersportföljen. Reglerna upprätthålls HÄR, i kod – styrelsen kan inte prata sig förbi dem.

Tidslinje (ärlig, utan att fuska med framtida priser):
  Mötet dag t (06:00) ser stängningskurser från dag t-1 och fattar beslut.
  Besluten blir 'väntande ordrar' och genomförs en timme efter börsens öppning samma dag
  (Stockholm 10:00, New York 10:30 = 16:30 svensk tid) till den verkliga kursen då.
  Kvällskörningen (src/fill.py) bokför dem; missas den gör nästa möte det.
"""
from __future__ import annotations

import json
import math

import pandas as pd
from dataclasses import dataclass, field, asdict
from pathlib import Path

from .data import MarketData
from .universe import FX_TICKER, currency_of


@dataclass
class Portfolio:
    start_date: str
    start_capital_sek: float
    cash_sek: float
    positions: dict = field(default_factory=dict)       # ticker -> {"shares": float, "cost_sek": float}
    pending_orders: list = field(default_factory=list)  # [{ticker, action, target_weight, reason, decided}]
    trades: list = field(default_factory=list)
    # ---- styrelsens dokumentation (levande dokument) ----
    policy: str = ""
    policy_history: list = field(default_factory=list)  # [{date, text, motivering}]
    theses: dict = field(default_factory=dict)           # ticker -> {tes, sälj_om, status, sedan}
    watch: list = field(default_factory=list)            # [{ticker, varför, sedan}]
    lessons: list = field(default_factory=list)          # [{date, text}] – en per möte
    lesson_book: list = field(default_factory=list)      # [{regel, typ, belägg, sedan}] – styrelsens samlade regler
    lesson_book_history: list = field(default_factory=list)  # [{date, antal, ändring}]
    decision_log: list = field(default_factory=list)     # [{date, ticker, action, target_weight, reason, status}]
    next_followup: str = ""
    owner_qa: list = field(default_factory=list)         # [{date, fråga, svar}]
    meetings: int = 0
    total_cost_usd: float = 0.0
    unreported_fills: list = field(default_factory=list)  # bokförda på kvällen, rapporteras vid nästa möte
    # ---- insättningar och andelsvärde (som en fond: insättningar köper andelar, de är ingen vinst) ----
    units: float = 0.0                                    # andelar; andelsvärde = nav / units (start 100)
    deposits: list = field(default_factory=list)          # [{date, amount_sek, unit_value, units, bench_sek}]
    themes: list = field(default_factory=list)            # omvärldsspanarens temabok
    lesson_archive: list = field(default_factory=list)    # regler som strukits ur boken [{regel, typ, sedan, struken, av}]
    audits: list = field(default_factory=list)            # revisorns veckorapporter
    # ---- kostnadsstyrning ----
    tier: int = 0                                         # index i cost_control.tiers
    tier_streak: dict = field(default_factory=dict)       # {"target": i, "days": n}
    tier_history: list = field(default_factory=list)      # [{date, from, to, nav, skäl}]
    cost_log: list = field(default_factory=list)          # [{date, usd, typ, steg}] – varje körning med AI
    extra_meetings: list = field(default_factory=list)    # [{date, källa, skäl}]
    last_meeting_date: str = ""                           # senaste fullständiga styrelsemöte
    credit_warned: str = ""                               # datum för senaste saldovarning

    # ---------- lagring ----------
    @classmethod
    def load_or_new(cls, path: Path, start_capital: float, today: str) -> "Portfolio":
        if path.exists():
            pf = cls(**json.loads(path.read_text()))
        else:
            pf = cls(start_date=today, start_capital_sek=start_capital, cash_sek=start_capital)
        if not pf.units:                       # före insättningar fanns: startkapitalet = andelar à 100 kr
            pf.units = pf.start_capital_sek / 100
        return pf

    # ---------- insättningar och avkastning ----------
    def unit_value(self, nav: float) -> float:
        return nav / self.units

    def total_return(self, nav: float) -> float:
        """Avkastning sedan start oberoende av insättningar (tidsviktad, som en fond)."""
        return self.unit_value(nav) / 100 - 1

    def invested_sek(self) -> float:
        return self.start_capital_sek + sum(d["amount_sek"] for d in self.deposits)

    def deposit(self, amount: float, date: str, nav: float, bench_sek: float | None) -> dict:
        """Insättning till aktuellt andelsvärde (nav före insättningen)."""
        uv = self.unit_value(nav)
        new_units = amount / uv
        self.units += new_units
        self.cash_sek += amount
        d = {"date": date, "amount_sek": amount, "unit_value": round(uv, 6), "units": round(new_units, 6),
             "bench_sek": bench_sek}
        self.deposits.append(d)
        return d

    def due_deposits(self, cfg: dict, today: str) -> list[str]:
        """Månader (ÅÅÅÅ-MM) vars insättning är förfallen men inte gjord: dagen har passerats."""
        if not cfg or not cfg.get("amount_sek"):
            return []
        done = {d["date"][:7] for d in self.deposits}
        y, mo = map(int, cfg["first_month"].split("-"))
        out = []
        while f"{y:04d}-{mo:02d}" <= today[:7]:
            ym = f"{y:04d}-{mo:02d}"
            if ym not in done and today >= f"{ym}-{int(cfg['day_of_month']):02d}":
                out.append(ym)
            y, mo = (y + 1, 1) if mo == 12 else (y, mo + 1)
        return out

    def shadow_bench_sek(self, bench_now: float | None, bench_start: float | None) -> float | None:
        """Vad samma insättningar hade varit värda i jämförelseindex (köpt samma dagar, inga avgifter)."""
        if not bench_now or not bench_start:
            return None
        v = self.start_capital_sek * bench_now / bench_start
        for d in self.deposits:
            if not d.get("bench_sek"):
                return None
            v += d["amount_sek"] * bench_now / d["bench_sek"]
        return v

    @staticmethod
    def migrate_history(path: Path, start_capital: float) -> None:
        """Lägger till kolumnen 'units' i state/history.csv (fanns inte före insättningarna)."""
        import csv
        if not path.exists():
            return
        rows = list(csv.DictReader(path.open()))
        if not rows or "units" in rows[0]:
            return
        fields = list(rows[0]) + ["units"]
        with path.open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            for r in rows:
                w.writerow({**r, "units": round(start_capital / 100, 6)})

    @staticmethod
    def adj_prev_nav(row: dict | None, units_now: float) -> float | None:
        """Förra mötets värde uttryckt i dagens antal andelar – så att en insättning inte syns som
        en uppgång. nav / adj_prev_nav - 1 = andelsvärdets förändring."""
        if not row:
            return None
        u = float(row.get("units") or 0)
        return float(row["nav_sek"]) / u * units_now if u else float(row["nav_sek"])

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False))

    # ---------- värdering ----------
    @staticmethod
    def fx(md: MarketData, currency: str) -> float:
        if currency == "SEK":
            return 1.0
        rate = md.last_price(FX_TICKER[currency])
        if rate is None or not math.isfinite(rate):
            raise RuntimeError(f"Saknar växelkurs {currency}/SEK – avbryter hellre än gissar.")
        return rate

    def value_of(self, ticker: str, md: MarketData) -> float:
        p = md.last_price(ticker)
        if p is None:
            raise RuntimeError(f"Saknar pris för innehavet {ticker} – avbryter hellre än gissar.")
        return self.positions[ticker]["shares"] * p * self.fx(md, currency_of(ticker))

    def nav(self, md: MarketData) -> float:
        return self.cash_sek + sum(self.value_of(t, md) for t in self.positions)

    def weights(self, md: MarketData) -> dict[str, float]:
        n = self.nav(md)
        return {t: self.value_of(t, md) / n for t in self.positions}

    # ---------- regler ----------
    def validate(self, decisions: list[dict], md: MarketData, rules: dict,
                 allowed: set[str]) -> tuple[list[dict], list[str]]:
        """Filtrerar styrelsens beslut mot de hårda reglerna. Returnerar (godkända, avslag-anteckningar)."""
        ok, notes = [], []
        seen: set[str] = set()
        for d in decisions:
            t, act = d.get("ticker"), d.get("action")
            if act not in ("buy", "sell"):
                continue
            if t in seen:
                notes.append(f"{t}: avslag – motstridigt/dubbelt beslut om samma instrument")
                continue
            seen.add(t)
            if t not in allowed:
                notes.append(f"{t}: avslag – fanns inte i dagens underlag (kandidater/bevakning/innehav)")
                continue
            if md.last_price(t) is None:
                notes.append(f"{t}: avslag – inget pris/okänd ticker")
                continue
            if act == "sell" and t not in self.positions:
                notes.append(f"{t}: avslag – äger inte innehavet")
                continue
            tw = float(d.get("target_weight", 0 if act == "sell" else rules["max_position_weight"]))
            if tw > rules["max_position_weight"]:
                d = {**d, "reason": f"{d.get('reason', '')} (begärde {tw:.0%}, sänkt till ägarens tak "
                                    f"{rules['max_position_weight']:.0%})"}
                tw = rules["max_position_weight"]
            if act == "buy" and t not in self.positions and len(self.positions) + sum(
                    1 for o in ok if o["action"] == "buy" and o["ticker"] not in self.positions) >= rules["max_positions"]:
                notes.append(f"{t}: avslag – max {rules['max_positions']} innehav")
                continue
            ok.append({**d, "target_weight": max(0.0, tw)})
            if len(ok) >= rules["max_orders_per_day"]:
                rest = decisions[decisions.index(d) + 1:]
                if rest:
                    notes.append(f"max {rules['max_orders_per_day']} ordrar/möte – "
                                 f"{', '.join(str(x.get('ticker')) for x in rest)} ignorerades")
                break
        return ok, notes

    # ---------- utförande ----------
    @staticmethod
    def _ref_price(md: MarketData, ticker: str, upto: str) -> float | None:
        """Stängningskursen som styrelsen såg när beslutet togs (t.o.m. upto)."""
        if ticker not in md.close:
            return None
        s = md.close[ticker].dropna()
        s = s[s.index <= upto]
        return float(s.iloc[-1]) if len(s) else None

    def fill_pending(self, md: MarketData, rules: dict, costs: dict, quoter) -> list[dict]:
        """Genomför väntande ordrar till verklig kurs vid utsatt tid (se execution.py).
        Ordrar vars tid inte passerat än ligger kvar. Storleken räknas på kurserna styrelsen
        såg vid beslutet (som en riktig order), priset är det verkliga vid affären.
        Affärerna görs i tidsordning – pengar från en försäljning i USA 16:30 finns inte
        för ett köp i Stockholm 10:00 samma dag."""
        from .execution import WAIT, MARKETS, STHLM, market_of

        fills, waiting, ready = [], [], []
        for o in self.pending_orders:
            decided_at = pd.Timestamp(o.get("decided_at") or f"{o['decided']}T05:00:00+00:00")
            q = quoter.quote(o["ticker"], decided_at)
            if q == WAIT:
                waiting.append(o)
            elif q is None:
                fills.append({**o, "status": "ej fylld – inget pris"})
            else:
                ready.append((o, q))

        # referensvärde per beslutsdag: portföljen värderad till kurserna styrelsen såg
        nav_ref: dict[str, float] = {}

        def ref(t: str, upto: str) -> float | None:
            px = self._ref_price(md, t, upto)
            if px is None:
                return None
            fx = 1.0 if currency_of(t) == "SEK" else self._ref_price(md, FX_TICKER[currency_of(t)], upto)
            return px * fx if fx else None

        for o, _ in ready:
            dd = o.get("data_date") or o["decided"]
            if o.get("nav_ref"):                 # portföljvärdet vid beslutet (sparas av mötet)
                nav_ref.setdefault(dd, float(o["nav_ref"]))
            if dd not in nav_ref:
                nav_ref[dd] = self.cash_sek + sum(p["shares"] * (ref(t, dd) or self._last_sek(md, t))
                                                  for t, p in self.positions.items())

        ready.sort(key=lambda x: (x[1].time.tz_convert("UTC"), x[0]["action"] != "sell"))
        for o, q in ready:
            t = o["ticker"]
            dd = o.get("data_date") or o["decided"]
            nav0 = nav_ref[dd]
            cur = currency_of(t)
            px_sek = q.price * q.fx
            ref_sek = ref(t, dd) or px_sek
            cost_rate = costs["commission"] + (costs["fx_fee"] if cur != "SEK" else 0)
            have = self.positions.get(t, {}).get("shares", 0.0)
            target_val = o["target_weight"] * nav0
            delta_shares = (target_val - have * ref_sek) / ref_sek   # ordern läggs i antal andelar

            if delta_shares < 0:  # sälj
                shares = have if target_val <= 0 else min(have, -delta_shares)
                sell_val = shares * px_sek
                if sell_val < rules["min_trade_sek"] and target_val > 0:
                    fills.append({**o, "status": "ej fylld – för liten"})
                    continue
                fee = sell_val * cost_rate
                pos = self.positions[t]
                pos["cost_sek"] *= (1 - shares / pos["shares"])
                pos["shares"] -= shares
                if pos["shares"] * px_sek < 1 or target_val <= 0:
                    del self.positions[t]
                self.cash_sek += sell_val - fee
                side, value = "sell", sell_val
            else:  # köp
                cash_floor = rules["min_cash_weight"] * nav0
                spendable = max(0.0, self.cash_sek - cash_floor)
                buy_val = min(delta_shares * px_sek, spendable / (1 + cost_rate))
                if buy_val < rules["min_trade_sek"]:
                    later_sell = any(x["action"] == "sell" and y.time > q.time for x, y in ready)
                    fills.append({**o, "status": "ej fylld – för lite kontanter" + (
                        f" kl {q.time.tz_convert(STHLM).strftime('%H:%M')} (försäljningen sker senare samma dag)"
                        if later_sell else " eller för liten")})
                    continue
                shares = buy_val / px_sek
                fee = buy_val * cost_rate
                pos = self.positions.setdefault(t, {"shares": 0.0, "cost_sek": 0.0})
                pos["shares"] += shares
                pos["cost_sek"] += buy_val + fee
                self.cash_sek -= buy_val + fee
                side, value = "buy", buy_val
            m = market_of(t)
            local = q.time.tz_convert(MARKETS[m][0])
            se = q.time.tz_convert(STHLM)
            rec = {"date": str(local.date()), "time": se.strftime("%H:%M"),
                   "time_local": f"{local.strftime('%H:%M')} {MARKETS[m][3]}",
                   "ticker": t, "side": side, "shares": round(shares, 4),
                   "price": round(q.price, 4), "currency": cur, "value_sek": round(value, 2),
                   "fee_sek": round(fee, 2), "price_source": q.source, "reason": o.get("reason", ""),
                   "decided": o.get("decided"), "steg": o.get("steg"), "version": o.get("version"),
                   "modeller": o.get("modeller"), "regler": o.get("regler")}
            if cur != "SEK":
                rec["fx"] = round(q.fx, 4)
                rec["fx_source"] = q.fx_source
            self.trades.append(rec)
            fills.append({**o, "status": "fylld", **rec})
        self.pending_orders = waiting
        for f in fills:
            for e in reversed(self.decision_log):
                if e.get("ticker") == f["ticker"] and e.get("date") == f.get("decided") and e.get("status") == "väntar":
                    e["status"] = (f"fylld {f['date']} {f['time']} @ {f['price']} {f['currency']}"
                                   if f.get("status") == "fylld" else f["status"])
                    break
        for t in list(self.theses):
            if t not in self.positions and not any(o["ticker"] == t for o in self.pending_orders):
                self.theses.pop(t)
        return fills

    def _last_sek(self, md: MarketData, ticker: str) -> float:
        p = md.last_price(ticker)
        if p is None:
            raise RuntimeError(f"Saknar pris för innehavet {ticker} – avbryter hellre än gissar.")
        return p * self.fx(md, currency_of(ticker))
