"""Bolagsdata för HELA universumet, sparad mellan möten (state/bolagsdata.json).

Nyckeltal ändras i princip bara när bolagen rapporterar, så varje instrument hämtas om
när datan är äldre än max_age_days. Det sprider Yahoo-anropen över veckan och gör att
screeningen kan leta efter lönsam tillväxt, rimlig värdering, rapportöverraskningar och
snabbväxande mindre bolag – inte bara kursrörelser.
"""
from __future__ import annotations

import json
import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, timedelta
from pathlib import Path

from . import data

log = logging.getLogger(__name__)


NAMES = {"mcap": "börsvärde_mdr", "pe": "pe_senaste_12m", "pe_f": "pe_framåt", "rev_g": "omsättningstillväxt",
         "earn_g": "vinsttillväxt", "gm": "bruttomarginal", "om": "rörelsemarginal", "pm": "vinstmarginal",
         "roe": "avkastning_eget_kapital", "de": "skuld_eget_kapital", "surp": "senaste_vinstöverraskning",
         "surp_avg": "snitt_vinstöverraskning_4_kvartal", "kvartal": "senaste_rapporterade_kvartal"}


def compact(f: dict) -> dict:
    """Det screeningen behöver, i korta nycklar."""
    k = f.get("nyckeltal", {})
    rep = f.get("senaste_rapporter") or []
    surps = [r["överraskning"] for r in rep if r.get("överraskning") is not None]
    out = {
        "typ": f.get("typ"), "sektor": f.get("sektor"),
        "mcap": k.get("börsvärde_mdr"), "valuta": k.get("valuta"),
        "pe": k.get("pe_senaste_12m"), "pe_f": k.get("pe_framåt"),
        "rev_g": k.get("omsättningstillväxt"), "earn_g": k.get("vinsttillväxt"),
        "gm": k.get("bruttomarginal"), "om": k.get("rörelsemarginal"), "pm": k.get("vinstmarginal"),
        "roe": k.get("avkastning_eget_kapital"), "de": k.get("skuld_eget_kapital"),
        "surp": surps[-1] if surps else None,
        "surp_avg": round(sum(surps) / len(surps), 3) if surps else None,
        "kvartal": rep[-1]["kvartal"] if rep else None,
    }
    return {a: b for a, b in out.items() if b is not None}


def load(path: Path) -> dict:
    try:
        return json.loads(path.read_text())
    except Exception:  # noqa: BLE001
        return {}


def save(path: Path, cache: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cache, ensure_ascii=False, sort_keys=True, separators=(",", ":")))


def refresh(cache: dict, tickers: list[str], today: str, max_age_days: int = 7,
            max_n: int = 400, time_budget_s: float = 300, workers: int = 3) -> dict:
    """Hämtar om det som saknas eller är för gammalt (saknas först i slumpad ordning, sedan äldst).
    Yahoo spärrar efter ~1 000 snabba anrop, därför högst max_n per gång. Stannar vid
    tidsgränsen eller om Yahoo slutar svara – resten tas nästa gång."""
    import random

    limit = str(date.fromisoformat(today) - timedelta(days=max_age_days))
    stale = [t for t in tickers if cache.get(t, {}).get("hämtad", "") <= limit]
    random.Random(today).shuffle(stale)          # ingen alfabetisk slagsida när mycket saknas
    todo = sorted(stale, key=lambda t: cache.get(t, {}).get("hämtad", ""))[:max_n]
    stats = {"att_hämta": len(todo), "hämtade": 0, "misslyckade": 0, "avbrutet": None}
    if not todo:
        return stats
    t0, fails_in_row = time.monotonic(), 0
    ex = ThreadPoolExecutor(max_workers=workers)

    def get(t: str) -> dict:
        time.sleep(0.15)                          # lugnt tempo mot Yahoo
        return data.fundamentals(t, today, True)

    futs = {ex.submit(get, t): t for t in todo}
    try:
        for fu in as_completed(futs):
            t = futs[fu]
            try:
                f = fu.result()
                if "all bolagsdata" in " ".join(f.get("saknas", [])):
                    raise ValueError("tomt svar")
                cache[t] = {"hämtad": today, **compact(f)}
                stats["hämtade"] += 1
                fails_in_row = 0
            except Exception as e:  # noqa: BLE001
                stats["misslyckade"] += 1
                fails_in_row += 1
                log.debug("bolagsdata %s: %s", t, e)
            if fails_in_row >= 25:
                stats["avbrutet"] = "Yahoo svarar inte (25 fel i rad)"
                break
            if time.monotonic() - t0 > time_budget_s:
                stats["avbrutet"] = f"tidsgräns {time_budget_s:.0f} s"
                break
    finally:
        ex.shutdown(wait=True, cancel_futures=True)
    stats["sekunder"] = round(time.monotonic() - t0)
    log.info("Bolagsdata: %s", stats)
    return stats


def fill(path: Path, batch: int = 300, pause_s: int = 120, rounds: int = 8) -> None:
    """Fyll på hela cachen i omgångar med paus emellan (Actions → Uppdatera bolagsdata)."""
    from .universe import build_universe

    today = str(date.today())
    cache = load(path)
    stocks = [t for t, rg in build_universe(europe=True).items() if rg in ("SE", "US", "EU")]
    for i in range(rounds):
        st = refresh(cache, stocks, today, max_n=batch, time_budget_s=600)
        save(path, cache)
        left = sum(1 for t in stocks if cache.get(t, {}).get("hämtad") != today)
        print(f"Omgång {i + 1}: {st} – {left} kvar")
        if not st["att_hämta"] or left == 0:
            break
        time.sleep(pause_s * (3 if st["avbrutet"] else 1))
    print(f"Klart: {sum(1 for t in stocks if t in cache)} av {len(stocks)} aktier har bolagsdata")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    logging.getLogger("yfinance").setLevel(logging.CRITICAL)
    fill(Path(__file__).resolve().parent.parent / "state/bolagsdata.json")
