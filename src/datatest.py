"""Testar nyheter och bolagsdata mot Yahoo – utan styrelse, utan API-nyckel, gratis.
Körs via Actions → Testa bolagsdata.   python -m src.datatest [TICKER ...]"""
from __future__ import annotations

import json
import sys
from datetime import date

from . import data

DEFAULT = ["VOLV-B.ST", "ERIC-B.ST", "TELIA.ST", "AAPL", "MRNA", "VTRS", "SPY", "XLE", "CL=F"]


def check_universe() -> None:
    """Hur många instrument finns i universumet, och vilka tickers saknar kursdata?"""
    from collections import Counter

    from .universe import build_universe

    uni = build_universe()
    print("Universum:", len(uni), dict(Counter(uni.values())))
    md = data.download(sorted(uni))
    ok = {t for t in md.close if md.close[t].dropna().shape[0] >= 220}
    bad = sorted(t for t in uni if t not in ok)
    print(f"Med minst 220 dagars kurshistorik: {len(ok)}. Utan: {len(bad)}")
    print("Utan (Stockholm/ETF):", [t for t in bad if uni[t] != "US"])


def main() -> None:
    if sys.argv[1:2] == ["--universe"]:
        check_universe()
        return
    if sys.argv[1:2] == ["--torrmote"]:
        # Hela mötet med riktiga data men fejkad styrelse, i en tom mapp. Inga AI-anrop,
        # ingen notis (testjobbet har inga hemligheter), inget sparas i repot.
        import subprocess

        subprocess.run([sys.executable, "-m", "src.main", "--fake-llm", "--root", "/tmp/torrmote"], check=True)
        lg = json.loads(next(__import__("pathlib").Path("/tmp/torrmote/logs").glob("*.json")).read_text())
        print("Bolagsdata:", lg.get("bolagsdata_uppdatering"))
        print("Kandidater per lins:", lg.get("kandidater_per_lins"))
        for c in lg["candidates"]:
            b = c.get("bolagsdata", {})
            print(f"  {c['ticker']:16} {c['varför_vald'][:28]:28} {b.get('typ', '?'):10} "
                  f"nyckeltal={len(b.get('nyckeltal', {}))} rapport={b.get('nästa_rapport', '–')} "
                  f"nyheter={len(c.get('nyheter', []))} saknas={b.get('saknas', [])}")
        print("Mål i underlaget:", bool(lg["memory_before"].get("ägarens_mål")),
              "| index:", lg["memory_before"].get("sedan_start_i_sek"))
        print("Underlagets storlek (tecken):", len(json.dumps(lg["candidates"], ensure_ascii=False)))
        return
    if sys.argv[1:2] == ["--wiki"]:
        import io

        import pandas as pd
        import requests

        from .universe import _UA
        html = requests.get(sys.argv[2], headers=_UA, timeout=30).text
        for i, tb in enumerate(pd.read_html(io.StringIO(html))):
            print(i, tb.shape, list(tb.columns)[:6], tb.iloc[:3, :2].values.tolist())
        return
    if sys.argv[1:2] == ["--refresh"]:
        # Hur snabbt och stabilt går det att hämta bolagsdata för N aktier i universumet?
        import random

        from . import fundcache
        from .universe import build_universe

        n = int(sys.argv[2]) if len(sys.argv) > 2 else 200
        stocks = [t for t, rg in build_universe().items() if rg in ("SE", "US")]
        random.seed(1)
        cache: dict = {}
        stats = fundcache.refresh(cache, random.sample(stocks, min(n, len(stocks))), str(date.today()))
        print("Resultat:", stats)
        filled = {k: sum(1 for v in cache.values() if k in v) for k in ("pe_f", "rev_g", "om", "roe", "surp", "mcap")}
        print("Antal med fält:", filled, "av", len(cache))
        print("Exempel:", json.dumps(dict(list(cache.items())[:3]), ensure_ascii=False))
        return
    tickers = sys.argv[1:] or DEFAULT
    today = str(date.today())
    total_chars = 0
    for t in tickers:
        f, n = data.fundamentals(t, today), data.headlines(t)
        block = json.dumps({"ticker": t, "bolagsdata": f, "nyheter": n}, ensure_ascii=False, indent=1)
        total_chars += len(json.dumps({"bolagsdata": f, "nyheter": n}, ensure_ascii=False))
        print(block)
        print(f"--> {t}: {len(f.get('nyckeltal', {}))} nyckeltal, {len(f.get('senaste_rapporter', []))} rapporter, "
              f"nästa rapport {f.get('nästa_rapport', '–')}, {len(n)} nyheter, saknas: {f.get('saknas', [])}\n")
    print(f"Snitt {total_chars // max(1, len(tickers))} tecken extra underlag per instrument")


if __name__ == "__main__":
    main()
