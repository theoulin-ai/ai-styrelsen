"""Testar nyheter och bolagsdata mot Yahoo – utan styrelse, utan API-nyckel, gratis.
Körs via Actions → Testa bolagsdata.   python -m src.datatest [TICKER ...]"""
from __future__ import annotations

import json
import sys
from datetime import date

from . import data

DEFAULT = ["VOLV-B.ST", "ERIC-B.ST", "TELIA.ST", "AAPL", "MRNA", "VTRS", "SPY", "XLE", "CL=F"]


def main() -> None:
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
