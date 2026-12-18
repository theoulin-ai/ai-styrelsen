"""När och till vilket pris styrelsens beslut genomförs.

Regel: ett beslut genomförs en timme (config: execution.delay_minutes) efter att börsen
öppnat – Stockholm 09:00 → 10:00, New York 09:30 → 10:30 (16:30 svensk tid) – första
börsdagen där den tidpunkten ligger EFTER beslutet. Priset är den verkliga kursen då,
från Yahoos minutdata. Inget fusk med facit: tidpunkten ligger alltid efter beslutet,
och en affär bokas först när tidpunkten har passerat.

Saknas minutdata (Yahoo spärrar eller instrumentet handlades inte just då) används den
första handeln efter tidpunkten samma dag, och finns ingen minutdata alls den dagen
används dagens stängningskurs. Vilken källa som användes sparas på varje affär.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date as Date, timedelta
from typing import Callable

import numpy as np
import pandas as pd

log = logging.getLogger(__name__)

STHLM = "Europe/Stockholm"
# marknad -> (tidszon, öppning, stängning, namn)
MARKETS = {
    "SE": ("Europe/Stockholm", (9, 0), (17, 30), "Stockholm"),
    "US": ("America/New_York", (9, 30), (16, 0), "New York"),
    "EU": ("Europe/Berlin", (9, 0), (17, 30), "Europa"),   # Xetra, Paris, Amsterdam m.fl. öppnar 09:00 CET
}
WAIT = "vänta"          # tidpunkten har inte passerat än – ordern ligger kvar
MAX_DAYS = 10           # ger upp en order som inte gått att genomföra på så här många dagar


def market_of(ticker: str) -> str:
    from .universe import region_of
    if ticker.endswith("=X"):           # valutakurser handlas dygnet runt – räknas som Stockholm
        return "SE"
    return region_of(ticker)


def _at(market: str, day: Date, hm: tuple[int, int], minutes: int = 0) -> pd.Timestamp:
    tz = MARKETS[market][0]
    return pd.Timestamp(year=day.year, month=day.month, day=day.day, hour=hm[0], minute=hm[1],
                        tz=tz) + pd.Timedelta(minutes=minutes)


def target_time(market: str, day: Date, delay: int) -> pd.Timestamp:
    return _at(market, day, MARKETS[market][1], delay)


def close_time(market: str, day: Date) -> pd.Timestamp:
    return _at(market, day, MARKETS[market][2])


def plan_text(ticker: str, delay: int) -> str:
    """Kort text till sidan: när ordern genomförs."""
    m = market_of(ticker)
    some_day = pd.Timestamp.now(tz=STHLM).date()
    t = target_time(m, some_day, delay)
    se = t.tz_convert(STHLM).strftime("%H:%M")
    if m == "SE":
        return f"Genomförs kl {se} i Stockholm"
    if m == "EU":
        return f"Genomförs kl {se} svensk tid (Europa)"
    return f"Genomförs kl {se} svensk tid ({t.strftime('%H:%M')} i New York)"


@dataclass
class Quote:
    price: float
    time: pd.Timestamp        # när affären skedde (med tidszon)
    source: str               # "minutdata" eller "stängningskurs (…)"
    fx: float = 1.0           # USD/SEK vid samma tidpunkt (1 för SEK)
    fx_source: str = ""


# ---------- minutdata ----------
def yahoo_intraday(ticker: str, start: Date, end: Date) -> pd.Series | None:
    """Öppningskurs per minut (eller per 5 min för äldre dagar) för [start, end].
    None = gick inte att hämta. Tom serie = Yahoo hade inget."""
    import yfinance as yf

    today = pd.Timestamp.now(tz="UTC").date()
    age = (today - start).days
    if age <= 28:
        interval, step = "1m", 7          # Yahoo: 1-minutersdata finns ~30 dagar bakåt, max 8 dagar per anrop
    elif age <= 58:
        interval, step = "5m", 59         # 5-minutersdata finns ~60 dagar bakåt
    else:
        return None
    parts = []
    s = start
    try:
        while s <= end:
            e = min(end, s + timedelta(days=step - 1))
            df = yf.Ticker(ticker).history(start=str(s), end=str(e + timedelta(days=1)), interval=interval,
                                           auto_adjust=False, prepost=False, raise_errors=False)
            if df is not None and not df.empty and "Open" in df:
                parts.append(df["Open"].dropna())
            s = e + timedelta(days=1)
    except Exception as ex:  # noqa: BLE001
        log.warning("Minutdata för %s gick inte att hämta: %s", ticker, ex)
        return None
    if not parts:
        return pd.Series(dtype=float)
    out = pd.concat(parts).sort_index()
    out = out[~out.index.duplicated()]
    if out.index.tz is None:
        out.index = out.index.tz_localize("UTC")
    return out


def synthetic_intraday(daily: pd.DataFrame) -> Callable[[str, Date, Date], pd.Series | None]:
    """Testläge utan internet: minutdata som går rakt från förra stängningen till dagens."""
    def fetch(ticker: str, start: Date, end: Date) -> pd.Series | None:
        if ticker not in daily:
            return pd.Series(dtype=float)
        s = daily[ticker].dropna()
        m = market_of(ticker)
        parts = []
        for i in range(1, len(s)):
            day = s.index[i].date()
            if not (start <= day <= end):
                continue
            idx = pd.date_range(_at(m, day, MARKETS[m][1]), close_time(m, day), freq="1min", inclusive="left")
            parts.append(pd.Series(np.linspace(s.iloc[i - 1], s.iloc[i], len(idx)), index=idx))
        return pd.concat(parts) if parts else pd.Series(dtype=float)
    return fetch


# ---------- hitta priset ----------
class Quoter:
    def __init__(self, md, now: pd.Timestamp, delay: int, window: int,
                 fetch: Callable[[str, Date, Date], pd.Series | None] = yahoo_intraday):
        self.md, self.now, self.delay, self.window, self.fetch = md, now, delay, window, fetch
        self._cache: dict[tuple, pd.Series | None] = {}

    def _series(self, ticker: str, start: Date) -> pd.Series | None:
        key = (ticker, start)
        if key not in self._cache:
            self._cache[key] = self.fetch(ticker, start, self.now.tz_convert(STHLM).date())
        return self._cache[key]

    def _daily(self, ticker: str) -> pd.Series:
        if ticker in self.md.close:
            s = self.md.close[ticker].dropna()
            s.index = [pd.Timestamp(i).date() for i in s.index]
            return s
        return pd.Series(dtype=float)

    def quote(self, ticker: str, decided_at: pd.Timestamp) -> Quote | str | None:
        """Quote = genomför till detta pris. WAIT = inte dags än. None = ge upp (inget pris)."""
        m = market_of(ticker)
        tz = MARKETS[m][0]
        first = decided_at.tz_convert(tz).date()
        series = self._series(ticker, first)
        daily = self._daily(ticker)
        known_last = max([d for d in daily.index] + ([series.index[-1].tz_convert(tz).date()]
                                                    if series is not None and len(series) else []),
                         default=None)
        for i in range(MAX_DAYS + 5):
            day = first + timedelta(days=i)
            if day.weekday() >= 5:
                continue
            tt = target_time(m, day, self.delay)
            if tt <= decided_at:
                continue                         # beslutet togs efter den tidpunkten – nästa dag
            if tt > self.now:
                return WAIT
            closed = self.now >= close_time(m, day) + pd.Timedelta(minutes=30)
            bars = series[series.index.tz_convert(tz).date == day] if series is not None and len(series) else None
            if bars is not None and len(bars):
                after = bars[bars.index >= tt]
                if len(after):
                    src = ("minutdata" if after.index[0] <= tt + pd.Timedelta(minutes=self.window)
                           else "minutdata (första handel efter utsatt tid)")
                    return self._with_fx(ticker, Quote(float(after.iloc[0]), after.index[0].tz_convert(tz), src))
                if not closed:
                    return WAIT
            if day in daily.index:
                if not closed:
                    return WAIT
                return self._with_fx(ticker, Quote(float(daily[day]), close_time(m, day),
                                                   "stängningskurs (minutdata saknades)"))
            # ingen handel alls den dagen: helgdag om det finns data från senare dagar
            if known_last is not None and known_last > day:
                continue
            return WAIT if (self.now - tt) < pd.Timedelta(days=MAX_DAYS) else None
        return None

    def _with_fx(self, ticker: str, q: Quote) -> Quote:
        from .universe import FX_TICKER, currency_of
        cur = currency_of(ticker)
        if cur == "SEK":
            return q
        fxt = FX_TICKER[cur]
        day = q.time.tz_convert(STHLM).date()
        s = self._series(fxt, day)
        if s is not None and len(s):
            near = s[(s.index <= q.time) & (s.index >= q.time - pd.Timedelta(hours=2))]
            if len(near):
                q.fx, q.fx_source = float(near.iloc[-1]), "minutdata"
                return q
        d = self._daily(fxt)
        d = d[d.index <= day]
        if len(d):
            q.fx, q.fx_source = float(d.iloc[-1]), f"dagskurs {d.index[-1]}"
            return q
        raise RuntimeError(f"Saknar växelkurs {cur}/SEK – avbryter hellre än gissar.")
