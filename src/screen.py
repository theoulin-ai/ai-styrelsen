"""Screening i kod (gratis): räknar nyckeltal för hela universumet och plockar ut
de mest intressanta kandidaterna ur flera "linser". Styrelsen väljer sedan bland dem.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .data import MarketData


def metrics(md: MarketData, tickers: list[str], min_days: int) -> pd.DataFrame:
    rows = []
    for t in tickers:
        if t not in md.close:
            continue
        c = md.close[t].dropna()
        if len(c) < min_days or c.iloc[-1] <= 0:
            continue
        v = md.volume[t].reindex(c.index).fillna(0) if t in md.volume else pd.Series(0, index=c.index)
        r = np.log(c).diff().dropna()
        last = c.iloc[-1]

        def ret(n: int) -> float:
            return float(last / c.iloc[-n - 1] - 1) if len(c) > n else np.nan

        sma50, sma200 = c.iloc[-50:].mean(), c.iloc[-200:].mean()
        vol20 = float(r.iloc[-20:].std() * np.sqrt(252))
        hi52 = c.iloc[-252:].max()
        v60 = v.iloc[-60:].mean()
        rows.append({
            "ticker": t,
            "price": float(last),
            "ret_1d": ret(1), "ret_5d": ret(5), "ret_1m": ret(21),
            "ret_3m": ret(63), "ret_12m": ret(252) if len(c) > 252 else ret(len(c) - 1),
            "mom_12_1": (c.iloc[-22] / c.iloc[0] - 1) if len(c) > 30 else np.nan,
            "vol_ann": vol20,
            "vs_sma50": float(last / sma50 - 1),
            "vs_sma200": float(last / sma200 - 1),
            "from_52w_high": float(last / hi52 - 1),
            "volume_ratio": float(v.iloc[-5:].mean() / v60) if v60 > 0 else np.nan,
            "move_z5": float(ret(5) / (r.iloc[-60:].std() * np.sqrt(5))) if r.iloc[-60:].std() > 0 else 0.0,
        })
    return pd.DataFrame(rows).set_index("ticker")


def pick_candidates(m: pd.DataFrame, regions: dict[str, str], n: int, min_se: int,
                    exclude: set[str]) -> pd.DataFrame:
    """Väljer kandidater ur fyra linser och märker varför de valdes."""
    pool = m.drop(index=[t for t in exclude if t in m.index])
    chosen: dict[str, str] = {}

    def take(df: pd.DataFrame, k: int, why: str) -> None:
        for t in df.index:
            if len([x for x in chosen if chosen[x] == why]) >= k:
                break
            chosen.setdefault(t, why)

    # 1. Trend: stark 12-1-månadersmomentum per risk, över 200-dagars snitt
    trend = pool[pool.vs_sma200 > 0].assign(s=lambda d: d.mom_12_1 / d.vol_ann.clip(lower=0.1))
    take(trend.sort_values("s", ascending=False), round(n * 0.45), "trend")
    # 2. Ovanliga rörelser senaste veckan (upp eller ner, justerat för volatilitet)
    take(pool.reindex(pool.move_z5.abs().sort_values(ascending=False).index), round(n * 0.25), "stor rörelse")
    # 3. Volymspik – något händer
    take(pool.sort_values("volume_ratio", ascending=False), round(n * 0.15), "volymspik")
    # 4. Fallna som vänder: långt under toppen men stigit senaste veckan
    rev = pool[(pool.from_52w_high < -0.3) & (pool.ret_5d > 0)]
    take(rev.sort_values("ret_5d", ascending=False), max(1, n - len(chosen)), "möjlig vändning")

    # Se till att Stockholm finns med
    se_have = sum(1 for t in chosen if regions.get(t) == "SE")
    if se_have < min_se:
        se = trend[[regions.get(t) == "SE" for t in trend.index]].sort_values("s", ascending=False)
        for t in se.index:
            if se_have >= min_se:
                break
            if t not in chosen:
                chosen[t] = "trend (Stockholm)"
                se_have += 1

    out = pool.loc[list(chosen)].copy()
    out["why"] = [chosen[t] for t in out.index]
    out["region"] = [regions.get(t, "?") for t in out.index]
    return out
