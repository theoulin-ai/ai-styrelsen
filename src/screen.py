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
    if not rows:   # t.ex. när spanarens enda förslag saknar kurser – tom tabell, inte krasch
        return pd.DataFrame(index=pd.Index([], name="ticker"))
    return pd.DataFrame(rows).set_index("ticker")


DEFAULT_LENSES = {"trend": 0.45, "stor rörelse": 0.25, "volymspik": 0.15, "möjlig vändning": 0.15}


def fundamentals_frame(cache: dict, tickers, usdsek: float | None, today: str, eursek: float | None = None) -> pd.DataFrame:
    """Bolagsdata (från fundcache) som tabell, bara aktier. Börsvärde räknas om till USD."""
    rows = {}
    for t in tickers:
        f = cache.get(t)
        if not f or f.get("typ") != "aktie":
            continue
        mcap = f.get("mcap")
        if mcap is not None and f.get("valuta") == "SEK" and usdsek:
            mcap = mcap / usdsek
        elif mcap is not None and f.get("valuta") == "EUR" and usdsek and eursek:
            mcap = mcap * eursek / usdsek
        elif f.get("valuta") not in (None, "USD", "SEK"):
            mcap = None
        rows[t] = {**{k: f.get(k) for k in ("pe", "pe_f", "rev_g", "earn_g", "gm", "om", "pm", "roe",
                                            "de", "surp", "surp_avg")},
                   "mcap_usd_mdr": mcap,
                   "kvartal_dagar": (pd.Timestamp(today) - pd.Timestamp(f["kvartal"])).days if f.get("kvartal") else None}
    return pd.DataFrame.from_dict(rows, orient="index").apply(pd.to_numeric, errors="coerce")


def pick_candidates(m: pd.DataFrame, regions: dict[str, str], n: int, min_se: int,
                    exclude: set[str], fund: pd.DataFrame | None = None,
                    lenses: dict[str, float] | None = None) -> pd.DataFrame:
    """Väljer kandidater ur flera "linser" och märker varför de valdes.
    Kurslinser: trend, stor rörelse, volymspik, möjlig vändning.
    Bolagslinser (kräver bolagsdata): lönsam tillväxt, kvalitet till rimligt pris,
    slog förväntan, snabbväxare (mindre bolag med hög tillväxt – framtidens vinnare)."""
    pool = m.drop(index=[t for t in exclude if t in m.index])
    fund = fund if fund is not None else pd.DataFrame()
    f = fund.reindex(pool.index.intersection(fund.index)) if len(fund) else pd.DataFrame()
    lenses = lenses or DEFAULT_LENSES
    total = sum(lenses.values()) or 1
    quota = {k: int(round(n * v / total)) for k, v in lenses.items()}
    chosen: dict[str, str] = {}

    def take(index, k: int, why: str) -> None:
        got = 0
        for t in index:
            if got >= k or len(chosen) >= n:
                break
            if t not in chosen:
                chosen[t] = why
                got += 1

    def col(name: str) -> pd.Series:
        return f[name] if name in f else pd.Series(np.nan, index=f.index)

    rank = {}
    # --- kurslinser ---
    trend = pool[pool.vs_sma200 > 0].assign(s=lambda d: d.mom_12_1 / d.vol_ann.clip(lower=0.1))
    rank["trend"] = trend.sort_values("s", ascending=False).index
    rank["stor rörelse"] = pool.move_z5.abs().sort_values(ascending=False).index
    rank["volymspik"] = pool.sort_values("volume_ratio", ascending=False).index
    rev = pool[(pool.from_52w_high < -0.3) & (pool.ret_5d > 0)]
    rank["möjlig vändning"] = rev.sort_values("ret_5d", ascending=False).index
    # --- bolagslinser ---
    if len(f):
        pe = col("pe_f").where(col("pe_f") > 0, col("pe"))
        g = f[(col("rev_g") >= 0.15) & (col("om") > 0) & ((col("earn_g") > 0) | (col("pm") > 0))
              & (pe.isna() | ((pe > 0) & (pe < 80)))]
        if len(g):
            sc = (col("rev_g").clip(upper=1) + 0.5 * col("earn_g").clip(0, 1).fillna(0) + col("om").clip(upper=0.6))
            rank["lönsam tillväxt"] = sc.reindex(g.index).sort_values(ascending=False).index
        q = f[(col("roe") >= 0.15) & (col("om") >= 0.10) & (col("de").isna() | (col("de") < 1.5))
              & (pe > 0) & (pe <= 25) & (col("rev_g").fillna(0) >= 0)]
        if len(q):
            sc = (col("roe").rank(pct=True) + (1 / pe).rank(pct=True) + col("om").rank(pct=True))
            rank["kvalitet till rimligt pris"] = sc.reindex(q.index).sort_values(ascending=False).index
        b = f[(col("surp") >= 0.05) & (col("surp_avg") >= 0) & (col("kvartal_dagar") <= 150)]
        if len(b):
            sc = col("surp").clip(upper=1) + 0.5 * col("surp_avg").clip(-1, 1)
            rank["slog förväntan"] = sc.reindex(b.index).sort_values(ascending=False).index
        u = f[(col("mcap_usd_mdr") < 15) & (col("rev_g") >= 0.25) & (col("gm").isna() | (col("gm") >= 0.35))
              & (col("om").isna() | (col("om") > -0.3))]
        if len(u):
            above = pool.reindex(u.index).vs_sma200.gt(0).astype(float)
            sc = col("rev_g").clip(upper=2) + 0.5 * col("gm").fillna(0.35) + 0.2 * above.reindex(col("rev_g").index).fillna(0)
            rank["snabbväxare"] = sc.reindex(u.index).sort_values(ascending=False).index

    # Bolagslinser först (de är få och träffsäkra), sedan kurslinserna; tomma platser → trend
    order = [k for k in lenses if k not in DEFAULT_LENSES] + [k for k in lenses if k in DEFAULT_LENSES]
    for k in order:
        take(rank.get(k, []), quota.get(k, 0), k)
    take(rank["trend"], n - len(chosen), "trend")

    # Se till att Stockholm finns med
    se_have = sum(1 for t in chosen if regions.get(t) == "SE")
    if se_have < min_se:
        se = [t for t in rank["trend"] if regions.get(t) == "SE" and t not in chosen]
        drop = [t for t in reversed(list(chosen)) if regions.get(t) != "SE" and chosen[t] == "trend"]
        for t in se[: min_se - se_have]:
            if drop and len(chosen) >= n:
                chosen.pop(drop.pop(0))
            chosen[t] = "trend (Stockholm)"

    out = pool.loc[list(chosen)].copy()
    out["why"] = [chosen[t] for t in out.index]
    out["region"] = [regions.get(t, "?") for t in out.index]
    return out
