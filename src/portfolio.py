"""Pappersportföljen. Reglerna upprätthålls HÄR, i kod – styrelsen kan inte prata sig förbi dem.

Tidslinje (ärlig, utan att fuska med framtida priser):
  Körning dag t (morgon) ser stängningskurser från dag t-1 och fattar beslut.
  Besluten blir 'väntande ordrar' och fylls vid NÄSTA körning till den senaste
  stängningskursen, dvs. ett pris som uppstod efter att beslutet fattades.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field, asdict
from pathlib import Path

from .data import MarketData
from .universe import currency_of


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
    lessons: list = field(default_factory=list)          # [{date, text}]
    decision_log: list = field(default_factory=list)     # [{date, ticker, action, target_weight, reason, status}]
    next_followup: str = ""
    owner_qa: list = field(default_factory=list)         # [{date, fråga, svar}]
    meetings: int = 0
    total_cost_usd: float = 0.0

    # ---------- lagring ----------
    @classmethod
    def load_or_new(cls, path: Path, start_capital: float, today: str) -> "Portfolio":
        if path.exists():
            return cls(**json.loads(path.read_text()))
        return cls(start_date=today, start_capital_sek=start_capital, cash_sek=start_capital)

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False))

    # ---------- värdering ----------
    @staticmethod
    def fx(md: MarketData, currency: str) -> float:
        if currency == "SEK":
            return 1.0
        rate = md.last_price("USDSEK=X")
        if rate is None or not math.isfinite(rate):
            raise RuntimeError("Saknar växelkurs USD/SEK – avbryter hellre än gissar.")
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
    def fill_pending(self, md: MarketData, rules: dict, costs: dict, fill_date: str) -> list[dict]:
        fills = []
        nav = self.nav(md)
        # sälj först så att det finns kontanter till köpen
        orders = sorted(self.pending_orders, key=lambda o: o["action"] != "sell")
        for o in orders:
            t = o["ticker"]
            price = md.last_price(t)
            if price is None:
                fills.append({**o, "status": "ej fylld – inget pris"})
                continue
            cur = currency_of(t)
            fx = self.fx(md, cur)
            px_sek = price * fx
            cost_rate = costs["commission"] + (costs["fx_fee"] if cur != "SEK" else 0)
            have_val = self.value_of(t, md) if t in self.positions else 0.0
            target_val = o["target_weight"] * nav
            delta = target_val - have_val

            if delta < 0:  # sälj
                sell_val = min(-delta, have_val)
                if sell_val < rules["min_trade_sek"] and target_val > 0:
                    fills.append({**o, "status": "ej fylld – för liten"})
                    continue
                shares = sell_val / px_sek
                fee = sell_val * cost_rate
                pos = self.positions[t]
                frac = shares / pos["shares"]
                pos["cost_sek"] *= (1 - frac)
                pos["shares"] -= shares
                if pos["shares"] * px_sek < 1 or target_val == 0:
                    del self.positions[t]
                self.cash_sek += sell_val - fee
                rec = {"date": fill_date, "ticker": t, "side": "sell", "shares": round(shares, 4),
                       "price": round(price, 4), "currency": cur, "value_sek": round(sell_val, 2),
                       "fee_sek": round(fee, 2), "reason": o.get("reason", "")}
            else:  # köp
                cash_floor = rules["min_cash_weight"] * nav
                spendable = max(0.0, self.cash_sek - cash_floor)
                buy_val = min(delta, spendable / (1 + cost_rate))
                if buy_val < rules["min_trade_sek"]:
                    fills.append({**o, "status": "ej fylld – för lite kontanter eller för liten"})
                    continue
                shares = buy_val / px_sek
                fee = buy_val * cost_rate
                pos = self.positions.setdefault(t, {"shares": 0.0, "cost_sek": 0.0})
                pos["shares"] += shares
                pos["cost_sek"] += buy_val + fee
                self.cash_sek -= buy_val + fee
                rec = {"date": fill_date, "ticker": t, "side": "buy", "shares": round(shares, 4),
                       "price": round(price, 4), "currency": cur, "value_sek": round(buy_val, 2),
                       "fee_sek": round(fee, 2), "reason": o.get("reason", "")}
            self.trades.append(rec)
            fills.append({**o, "status": "fylld", **rec})
        self.pending_orders = []
        for f in fills:
            for e in reversed(self.decision_log):
                if e.get("ticker") == f["ticker"] and e.get("date") == f.get("decided") and e.get("status") == "väntar":
                    e["status"] = (f"fylld {f['date']} @ {f['price']} {f['currency']}"
                                   if f.get("status") == "fylld" else f["status"])
                    break
        for t in list(self.theses):
            if t not in self.positions and not any(o["ticker"] == t for o in self.pending_orders):
                self.theses.pop(t)
        return fills
