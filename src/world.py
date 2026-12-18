"""Omvärldsspanaren: läser världsnyheter (RSS) och letar efter behov som håller på att uppstå.

Kedjan: något händer i världen -> ett nytt behov/problem -> vem löser det -> vilket börsbolag tjänar på det.
Spanaren föreslår högst några tickers per möte. Koden kontrollerar att de finns och hämtar kurser och
bolagsdata, så att resten av styrelsen kan pröva förslagen mot siffror innan något köps.
"""
from __future__ import annotations

import html
import logging
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

log = logging.getLogger(__name__)

TICKER_RE = re.compile(r"^[A-Z0-9][A-Z0-9\-]{0,9}(\.(ST|DE|F|PA|AS|MI|MC|HE|BR|VI|LS|IR))?$")
MAX_THEMES = 25


def _txt(s: str | None, n: int) -> str:
    s = html.unescape(re.sub(r"<[^>]+>", " ", s or ""))
    s = re.sub(r"\s+", " ", s).strip()
    return s[:n]


def _date(s: str | None) -> datetime | None:
    if not s:
        return None
    try:
        d = parsedate_to_datetime(s)
    except Exception:  # noqa: BLE001
        try:
            d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        except Exception:  # noqa: BLE001
            return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def parse_feed(xml: bytes, source: str) -> list[dict]:
    root = ET.fromstring(xml)
    out = []
    items = root.findall(".//item")
    if items:   # RSS
        for it in items:
            out.append({"källa": source, "rubrik": _txt(it.findtext("title"), 200),
                        "text": _txt(it.findtext("description"), 300), "tid": _date(it.findtext("pubDate"))})
    else:       # Atom
        ns = {"a": "http://www.w3.org/2005/Atom"}
        for e in root.findall("a:entry", ns):
            out.append({"källa": source, "rubrik": _txt(e.findtext("a:title", namespaces=ns), 200),
                        "text": _txt(e.findtext("a:summary", namespaces=ns), 300),
                        "tid": _date(e.findtext("a:updated", namespaces=ns) or e.findtext("a:published", namespaces=ns))})
    return [x for x in out if x["rubrik"]]


def headlines(feeds: dict, max_total: int = 90, per_feed: int = 12, days: int = 4, offline: bool = False) -> tuple[list[dict], dict]:
    """Hämtar rubriker från alla flöden. Returnerar (rubriker, antal per källa) – ett trasigt flöde stoppar inget."""
    if offline:
        demo = [("Test", "Containers lost at sea rise as storms intensify on Pacific routes",
                 "Insurers say losses of containers overboard are a growing problem for shipping lines."),
                ("Test", "EU approves new rules for battery recycling",
                 "Manufacturers must recover a larger share of lithium and cobalt from 2027."),
                ("Test", "Data centres strain power grids in Northern Europe",
                 "Grid operators warn of connection queues as AI demand grows.")]
        return [{"nr": i, "källa": k, "rubrik": r, "text": t, "datum": None} for i, (k, r, t) in enumerate(demo)], {"Test": 3}
    import requests

    cut = datetime.now(timezone.utc) - timedelta(days=days)
    seen, out, stats = set(), [], {}
    for name, url in feeds.items():
        try:
            resp = requests.get(url, timeout=15, headers={"User-Agent": "Mozilla/5.0 (AI-styrelsen; RSS)"})
            resp.raise_for_status()
            items = parse_feed(resp.content, name)
        except Exception as e:  # noqa: BLE001
            log.warning("Nyhetsflödet %s gick inte att läsa: %s", name, e)
            stats[name] = 0
            continue
        items = [x for x in items if x["tid"] is None or x["tid"] >= cut]
        n = 0
        for x in items:
            key = re.sub(r"[^a-zåäö0-9]", "", x["rubrik"].lower())[:80]
            if key in seen:
                continue
            seen.add(key)
            out.append(x)
            n += 1
            if n >= per_feed:
                break
        stats[name] = n
    # nyast först, sedan begränsa – men varje källa har redan fått sin kvot
    out.sort(key=lambda x: x["tid"] or cut, reverse=True)
    out = out[:max_total]
    log.info("Omvärldsnyheter: %d rubriker (%s)", len(out), ", ".join(f"{k} {v}" for k, v in stats.items()))
    return [{"nr": i, "källa": x["källa"], "rubrik": x["rubrik"], "text": x["text"],
             "datum": x["tid"].date().isoformat() if x["tid"] else None} for i, x in enumerate(out)], stats


def clean_proposals(raw, max_n: int) -> tuple[list[dict], list[str]]:
    """Godtar bara tickers i Yahoo-format som portföljen kan handla: USA, Stockholm (.ST) eller euro-börser."""
    ok, notes = [], []
    for p in raw or []:
        if not isinstance(p, dict):
            continue
        t = str(p.get("ticker", "")).strip().upper()
        if not TICKER_RE.match(t):
            notes.append(f"{t or '?'}: bara USA, Stockholm (.ST) och euro-börser (.DE, .PA, .AS, .HE m.fl.) kan handlas")
            continue
        if t in {x["ticker"] for x in ok}:
            continue
        ok.append({"ticker": t, "tema": str(p.get("tema") or "")[:120], "varför": str(p.get("varför") or "")[:400]})
    return ok[:max_n], notes


def merge_themes(old: list[dict], new, date: str) -> list[dict]:
    if not isinstance(new, list):
        return old
    since = {t.get("tema"): t.get("sedan", date) for t in old}
    out = []
    for t in new:
        if not isinstance(t, dict) or not t.get("tema"):
            continue
        out.append({"tema": str(t["tema"])[:120], "behov": str(t.get("behov") or "")[:400],
                    "vem_tjänar": str(t.get("vem_tjänar") or "")[:300],
                    "tickers": [str(x).upper() for x in (t.get("tickers") or [])][:8],
                    "status": t.get("status") if t.get("status") in ("ny", "bevakas", "förstärkt", "försvagad", "avskriven") else "bevakas",
                    "belägg": str(t.get("belägg") or "")[:300],
                    "sedan": since.get(t["tema"], date), "uppdaterad": date})
    return out[:MAX_THEMES] or old
