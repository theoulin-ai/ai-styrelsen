"""Hämtar kurser, volymer och nyhetsrubriker (gratis via yfinance)."""
from __future__ import annotations

import logging
from dataclasses import dataclass

import numpy as np
import pandas as pd

log = logging.getLogger(__name__)


@dataclass
class MarketData:
    close: pd.DataFrame   # index = datum, kolumner = tickers
    volume: pd.DataFrame

    def last_date(self) -> pd.Timestamp:
        return self.close.dropna(how="all").index[-1]

    def last_price(self, ticker: str) -> float | None:
        if ticker not in self.close:
            return None
        s = self.close[ticker].dropna()
        return float(s.iloc[-1]) if len(s) else None


def download(tickers: list[str], period: str = "14mo") -> MarketData:
    import yfinance as yf

    log.info("Hämtar kurser för %d instrument …", len(tickers))
    frames_c, frames_v = [], []
    for i in range(0, len(tickers), 200):  # i omgångar så att Yahoo inte stryper
        chunk = tickers[i : i + 200]
        df = yf.download(chunk, period=period, auto_adjust=True, progress=False,
                         threads=True, group_by="column")
        if df.empty:
            continue
        frames_c.append(df["Close"] if isinstance(df.columns, pd.MultiIndex) else df[["Close"]].rename(columns={"Close": chunk[0]}))
        frames_v.append(df["Volume"] if isinstance(df.columns, pd.MultiIndex) else df[["Volume"]].rename(columns={"Volume": chunk[0]}))
    close = pd.concat(frames_c, axis=1).sort_index()
    volume = pd.concat(frames_v, axis=1).sort_index()
    close = close.loc[:, close.notna().sum() > 0]
    log.info("Fick data för %d av %d", close.shape[1], len(tickers))
    return MarketData(close=close, volume=volume.reindex(columns=close.columns))


def headlines(ticker: str, n: int = 5) -> list[str]:
    """Senaste nyhetsrubrikerna. Tom lista om inget finns – då vet styrelsen det."""
    try:
        import yfinance as yf

        items = yf.Ticker(ticker).news or []
        out = []
        for it in items[:n]:
            c = it.get("content", it)
            title = c.get("title")
            date = (c.get("pubDate") or c.get("providerPublishTime") or "")
            if title:
                out.append(f"{str(date)[:10]} {title}")
        return out
    except Exception as e:  # noqa: BLE001
        log.debug("inga nyheter för %s: %s", ticker, e)
        return []


# ---------- syntetisk data för test utan internet ----------
def synthetic(tickers: list[str], end: str, days: int = 300, seed: int = 1) -> MarketData:
    # samma "historia" varje gång, avskuren vid end – så att flera testdagar hänger ihop
    rng = np.random.default_rng(seed)
    full = pd.bdate_range(end="2027-12-31", periods=days + 600)
    days = len(full)
    idx = full
    close, vol = {}, {}
    for t in tickers:
        drift = rng.normal(0.0003, 0.0008)
        sigma = rng.uniform(0.008, 0.03)
        start = 10.0 if t == "USDSEK=X" else rng.uniform(20, 400)
        if t == "USDSEK=X":
            sigma, drift = 0.004, 0.0
        r = rng.normal(drift, sigma, days)
        close[t] = start * np.exp(np.cumsum(r))
        vol[t] = rng.lognormal(13, 0.4, days)
    c, v = pd.DataFrame(close, index=idx), pd.DataFrame(vol, index=idx)
    keep = idx <= pd.Timestamp(end)
    return MarketData(c[keep], v[keep])
