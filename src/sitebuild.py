"""Bygger om webbsidan med färska kursgrafer – utan möte, utan AI-anrop, utan affärer.

    python -m src.sitebuild
Test utan internet:  python -m src.sitebuild --offline --root /tmp/test

Används av Actions → Bygg webbsidan, t.ex. efter en ändring av sidans utseende.
Portföljen, besluten och protokollen ändras inte; bara kursgraferna, namnen och sidan.
"""
from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

import pandas as pd
import yaml

from . import data, site
from .portfolio import Portfolio

ROOT = Path(__file__).resolve().parent.parent
log = logging.getLogger("styrelsen.sida")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true", help="syntetisk data (test)")
    ap.add_argument("--root", default=str(ROOT))
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    cfg = yaml.safe_load((ROOT / "config.yaml").read_text())
    base = Path(a.root)
    sida_p, state_p = base / "state/sida.json", base / "state/portfolio.json"
    if not sida_p.exists() or not state_p.exists():
        log.info("Ingen sida eller portfölj än – byggs vid första mötet.")
        return
    sd = json.loads(sida_p.read_text())
    pf = Portfolio.load_or_new(state_p, cfg["portfolio"]["start_capital_sek"], "")
    tickers = sorted(set(site.chart_tickers(pf)) | {"USDSEK=X", "EURSEK=X"})
    today = str(pd.Timestamp.now(tz="Europe/Stockholm").date())
    md = data.synthetic(tickers, end=today) if a.offline else data.download(tickers, period="6mo")
    site.enrich(sd, pf, md, offline=a.offline)
    site.render(sd, base / "docs/index.html", pf=pf)
    sida_p.write_text(json.dumps(sd, ensure_ascii=False, default=str))
    n = sum(1 for c in sd["charts"].values() if c.get("do"))
    log.info("Sidan byggd: %d instrument med kursgraf av %d.", n, len(sd["charts"]))


if __name__ == "__main__":
    main()
