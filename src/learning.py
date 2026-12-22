"""Styrelsens lärande: facit på gamla affärer och en lärdomsbok som följer med till varje möte.

Modellen själv tränas aldrig om. Det som utvecklas är styrelsens eget underlag:
- facit():   hur varje genomförd affär har gått sedan dess, i SEK och mot ACWI i SEK,
             med innehavstid och en ärlig bedömning av hur mycket som är brus.
- lärdomsboken: högst rules.max_lessons regler som ordföranden själv underhåller (lägger till,
             slår ihop, skärper, stryker). Inget faller bort bara för att det är gammalt.
"""
from __future__ import annotations

import math
import statistics as st

import numpy as np
import pandas as pd

from .universe import FX_TICKER, currency_of

MAX_RULES = 60   # standard om config saknar rules.max_lessons
MAX_TRADES_SHOWN = 40
# När en regel räknas som belagd (kan ändras i config: lessons)
EVIDENCE = {"min_tickers": 5, "min_days": 20, "min_ratio": 2.0}


# ---------- hur säker är en regel? Räknas i kod, aldrig av modellen ----------
def _cases(x) -> list[str]:
    """Modellens lista med affärer -> ["TICKER ÅÅÅÅ-MM-DD", ...] utan dubbletter."""
    out = []
    for c in x if isinstance(x, list) else []:
        if isinstance(c, dict):
            c = f"{c.get('ticker')} {c.get('datum') or c.get('date')}"
        w = str(c).split()
        if len(w) == 2 and w not in out:
            out.append(w)
    return [" ".join(w) for w in out][:60]


def annotate(book: list[dict], trades: list[dict], date: str, ev: dict | None = None) -> list[dict]:
    """Sätter status på varje regel:
    rutin   – räkning, datatolkning och arbetssätt. Gäller direkt och kan inte prövas med affärer.
    hypotes – en placeringsregel med för få affärer bakom sig.
    belagd  – minst min_tickers olika instrument med genomförda affärer som är minst min_days börsdagar
              gamla, och minst min_ratio gånger fler för än emot.
    Bara affärer som finns i portföljens bok räknas. Flera affärer i samma instrument räknas som en."""
    ev = {**EVIDENCE, **(ev or {})}
    real = {(t["ticker"], t["date"]) for t in trades}

    def check(cases):
        ok = [c for c in _cases(cases) if tuple(c.split()) in real]
        ripe = {c.split()[0] for c in ok if int(np.busday_count(c.split()[1], date)) >= ev["min_days"]}
        return ok, ripe

    out = []
    for r in book:
        pro, pro_t = check(r.get("affärer"))
        con, con_t = check(r.get("affärer_emot"))
        grund = "rutin" if r.get("grund") == "rutin" and r.get("typ") == "process" else "affärer"
        if grund == "rutin":
            status = "rutin"
        else:
            status = "belagd" if (len(pro_t) >= ev["min_tickers"]
                                  and len(pro_t) >= ev["min_ratio"] * len(con_t)) else "hypotes"
        out.append({**r, "grund": grund, "affärer": pro, "affärer_emot": con, "status": status,
                    "mogna_för": len(pro_t), "mogna_emot": len(con_t)})
    return out


def status_text(r: dict) -> str:
    if r.get("status") in (None, "rutin"):
        return r.get("status") or ""
    n = len({c.split()[0] for c in r.get("affärer") or []})
    return (f"{r['status']}, {n} instrument varav {r.get('mogna_för', 0)} mogna"
            + (f", {r['mogna_emot']} emot" if r.get("mogna_emot") else ""))


def _close_on(md, ticker: str, date: str) -> float | None:
    """Stängningskurs på datumet (eller senaste stängning före)."""
    if ticker not in md.close:
        return None
    s = md.close[ticker].dropna()
    s = s[s.index <= pd.Timestamp(date)]
    return float(s.iloc[-1]) if len(s) else None


def _sek(md, ticker: str, price: float | None, date: str | None) -> float | None:
    if price is None:
        return None
    if currency_of(ticker) == "SEK":
        return price
    fxt = FX_TICKER[currency_of(ticker)]
    fx = _close_on(md, fxt, date) if date else md.last_price(fxt)
    return price * fx if fx else None


def _r(x, n=4):
    return None if x is None or not math.isfinite(x) else round(x, n)


def facit(trades: list[dict], md, bench: str = "ACWI", index_funds: set | None = None,
          max_rows: int = MAX_TRADES_SHOWN) -> dict:
    """Utfall för varje genomförd affär sedan den gjordes, mot jämförelseindex (båda i SEK)."""
    index_funds = index_funds or set()
    last = md.last_date()
    b_now = _sek(md, bench, md.last_price(bench), None)
    rows = []
    for t in trades:
        tk, d = t["ticker"], t["date"]
        p_now = _sek(md, tk, md.last_price(tk), None)
        p_then = t["price"] * (t.get("fx") or 1) if currency_of(tk) != "SEK" else t["price"]
        b_then = _sek(md, bench, _close_on(md, bench, d), d)
        if not (p_now and p_then and b_now and b_then):
            continue
        ret, b_ret = p_now / p_then - 1, b_now / b_then - 1
        days = int(np.busday_count(pd.Timestamp(d).date(), last.date()))
        rows.append({
            "datum": d, "ticker": tk, "affär": "köp" if t["side"] == "buy" else "sälj",
            "typ": "indexfond" if tk in index_funds else "enskilt",
            "börsdagar_sedan": days,
            "kurs_sedan_sek": _r(ret), "acwi_sedan_sek": _r(b_ret),
            # köp: >0 = slog index sedan köpet. sälj: >0 = aktien gick BÄTTRE än index efter att vi sålde.
            "mot_acwi": _r(ret - b_ret),
            "skäl": (t.get("reason") or "")[:220],
            "steg": t.get("steg"), "version": t.get("version"), "modeller_vid_köp": t.get("modeller"),
        })

    def summary(rs, sell=False):
        if not rs:
            return None
        ex = [x["mot_acwi"] for x in rs]
        return {
            "antal": len(rs),
            ("andel_där_aktien_sedan_gick_sämre_än_acwi" if sell else "andel_som_slagit_acwi"):
                round(sum(e < 0 for e in ex) / len(rs), 2) if sell else round(sum(e > 0 for e in ex) / len(rs), 2),
            "median_mot_acwi": _r(st.median(ex)),
            "median_börsdagar": int(st.median(x["börsdagar_sedan"] for x in rs)),
        }

    buys = [x for x in rows if x["affär"] == "köp"]

    def by(key, groups):
        """Prövar analysmodellerna: hur har köp i varje grupp gått mot ACWI?"""
        res = {}
        for name, test in groups:
            g = [x for x in buys if x["typ"] == "enskilt" and (x.get("modeller_vid_köp") or {}).get(key) is not None
                 and test((x["modeller_vid_köp"])[key])]
            if g:
                res[name] = {"antal": len(g), "median_mot_acwi": _r(st.median(x["mot_acwi"] for x in g))}
        return res or None
    sells = [x for x in rows if x["affär"] == "sälj"]
    med_days = int(st.median(x["börsdagar_sedan"] for x in rows)) if rows else 0
    n_single = sum(x["typ"] == "enskilt" for x in buys)
    if med_days < 20 or n_single < 10:
        note = ("Mycket kort tid och få affärer: utfallen är nästan bara brus. Lär er av processfel "
                "(räknefel, datatolkning, regelbrott), inte av att enskilda aktier gått upp eller ned.")
    elif med_days < 60 or n_single < 30:
        note = ("Kort tid: utfallen är fortfarande till stor del brus. Dra bara slutsatser av mönster som "
                "upprepas över många affärer, och jämför alltid mot ACWI.")
    else:
        note = ("Tillräckligt underlag för att börja se mönster, men behandla dem som hypoteser och "
                "jämför alltid mot ACWI efter avgifter.")
    return {
        "jämförelse": f"{bench} i SEK, från stängningen affärsdagen till senaste stängning",
        "tillförlitlighet": note,
        "köp_enskilda": summary([x for x in buys if x["typ"] == "enskilt"]),
        "köp_indexfonder": summary([x for x in buys if x["typ"] == "indexfond"]),
        "sälj": summary(sells, sell=True),
        "modellerna_prövade": {k: v for k, v in {
            "piotroski_f": by("f_nivå", [("stark", lambda v: v == "stark"), ("medel", lambda v: v == "medel"),
                                          ("svag", lambda v: v == "svag")]),
            "altman_z": by("z_zon", [("säker", lambda v: v == "säker"), ("gråzon/risk", lambda v: v != "säker")]),
            "värderank": by("rank_värde", [("billigast hälften", lambda v: v >= 50), ("dyrast hälften", lambda v: v < 50)]),
        }.items() if v} or None,
        "affärer": rows[-max_rows:],
        "antal_affärer_totalt": len(rows),
    }


def apply_book(old: list[dict], new, date: str, max_rules: int = MAX_RULES) -> list[dict] | None:
    """Tar ordförandens nya lärdomsbok och returnerar den städad, eller None om den är ogiltig."""
    rules = new.get("regler") if isinstance(new, dict) else new
    if not isinstance(rules, list):
        return None
    since = {r["regel"]: r.get("sedan", date) for r in old}
    prev = {r["regel"]: r for r in old}
    out = []
    for r in rules:
        if isinstance(r, str):
            r = {"regel": r}
        if not isinstance(r, dict) or not str(r.get("regel", "")).strip():
            continue
        txt = str(r["regel"]).strip()
        typ = r.get("typ") if r.get("typ") in ("process", "utfall", "marknad") else "process"
        out.append({"regel": txt, "typ": typ, "belägg": str(r.get("belägg") or "")[:200],
                    "sedan": since.get(txt, date),
                    # utelämnade fält ärvs från samma regel i den gamla boken
                    **{k: r[k] if r.get(k) is not None else prev.get(txt, {}).get(k)
                       for k in ("grund", "affärer", "affärer_emot")}})
    order = {"process": 0, "marknad": 1, "utfall": 2}
    out = sorted(out[:max_rules], key=lambda r: order[r["typ"]])   # stabil: behåller ordningen inom typ
    return out or None


# ---------- text till rapport och levande dokument ----------
def _pc(x) -> str:
    return "–" if x is None else f"{x * 100:+.1f} %".replace(".", ",").replace("-", "−")


def book_md(book: list[dict], history: list[dict]) -> list[str]:
    if not book:
        return ["_Lärdomsboken byggs vid nästa möte._", ""]
    L, i = [], 0
    for typ, name in (("process", "Process – räkning, data, regler"), ("marknad", "Marknad"),
                      ("utfall", "Utfall – vad som fungerat")):
        rs = [r for r in book if r["typ"] == typ]
        if not rs:
            continue
        L += [f"**{name}**", ""]
        for r in rs:
            i += 1
            tag = f"**[{status_text(r)}]** " if r.get("status") else ""
            L.append(f"{i}. {tag}{r['regel']} _(sedan {r['sedan']}{', ' + r['belägg'] if r.get('belägg') else ''})_")
        L.append("")
    if history:
        h = history[-1]
        L += ["", f"_Senast ändrad {h['date']}: {h['ändring']}_"]
    return L + [""]


def facit_md(f: dict | None) -> list[str]:
    if not f or not f.get("affärer"):
        return ["_Inga genomförda affärer att utvärdera än._", ""]
    L = [f"_Jämförelse: {f['jämförelse']}. {f['tillförlitlighet']}_", ""]
    for key, name in (("köp_enskilda", "Köp av enskilda aktier"), ("köp_indexfonder", "Köp av indexfonder")):
        s = f.get(key)
        if s:
            L.append(f"- **{name}:** {s['antal']} st, {s['andel_som_slagit_acwi']:.0%} har slagit ACWI sedan köpet, "
                     f"median {_pc(s['median_mot_acwi'])} mot ACWI efter {s['median_börsdagar']} börsdagar.")
    s = f.get("sälj")
    if s:
        L.append(f"- **Sälj:** {s['antal']} st, i {s['andel_där_aktien_sedan_gick_sämre_än_acwi']:.0%} av fallen har "
                 f"aktien sedan gått sämre än ACWI (bra sälj), median {_pc(s['median_mot_acwi'])} mot ACWI.")
    L += ["", "| Datum | Affär | Börsdagar | Kurs sedan (SEK) | ACWI sedan | Mot ACWI |", "|---|---|---|---|---|---|"]
    for x in reversed(f["affärer"]):
        L.append(f"| {x['datum']} | {x['affär'].capitalize()} {x['ticker']} | {x['börsdagar_sedan']} | "
                 f"{_pc(x['kurs_sedan_sek'])} | {_pc(x['acwi_sedan_sek'])} | {_pc(x['mot_acwi'])} |")
    return L + ["", "_För sälj betyder plus att aktien gått bättre än ACWI efter att vi sålde._", ""]


def set_book(pf, new_book: list[dict], date: str, by: str, change: str) -> None:
    """Byter lärdomsbok och flyttar strukna regler till arkivet – inget försvinner."""
    keep = {r["regel"] for r in new_book}
    for r in pf.lesson_book:
        if r["regel"] not in keep:
            pf.lesson_archive.append({**r, "struken": date, "av": by})
    pf.lesson_book = new_book
    pf.lesson_book_history.append({"date": date, "antal": len(new_book), "ändring": change or "–", "av": by})


def apply_changes(book: list[dict], changes, date: str, max_rules: int = MAX_RULES,
                  max_changes: int = 5) -> tuple[list[dict] | None, list[str]]:
    """Ordförandens ändringar i boken: lägg_till / ändra nr / stryk nr. Högst max_changes per möte.
    Returnerar (ny bok eller None om inget ändrats, beskrivningar)."""
    if not isinstance(changes, list) or not changes:
        return None, []
    new = [dict(r) for r in book]
    drop, done = set(), []
    for c in changes[:max_changes]:
        if not isinstance(c, dict):
            continue
        op = str(c.get("gör") or "").replace("_", " ").strip()
        try:
            nr = int(c.get("nr")) if c.get("nr") not in (None, "") else None
        except (TypeError, ValueError):
            nr = None
        typ = c.get("typ") if c.get("typ") in ("process", "utfall", "marknad") else None
        txt = str(c.get("regel") or "").strip()
        if op.startswith("lägg") and txt:
            if txt not in {r["regel"] for r in new}:
                new.append({"regel": txt, "typ": typ or "process", "belägg": str(c.get("belägg") or "")[:200], "sedan": date,
                            "grund": c.get("grund"), "affärer": _cases(c.get("affärer")),
                            "affärer_emot": _cases(c.get("affärer_emot"))})
                done.append(f"ny: {txt[:80]}")
        elif op.startswith("ändra") and nr and 1 <= nr <= len(book) and (
                txt or c.get("affärer") or c.get("affärer_emot") or c.get("grund")):
            old = new[nr - 1]
            new[nr - 1] = {**old, "regel": txt or old["regel"], "grund": c.get("grund") or old.get("grund"),
                           # nya affärer läggs till de gamla – belägg försvinner aldrig i tysthet
                           "affärer": _cases((old.get("affärer") or []) + _cases(c.get("affärer"))),
                           "affärer_emot": _cases((old.get("affärer_emot") or []) + _cases(c.get("affärer_emot"))), "typ": typ or old["typ"],
                           "belägg": str(c.get("belägg") or old.get("belägg") or "")[:200]}
            done.append(f"ändrad nr {nr}")
        elif op.startswith("stryk") and nr and 1 <= nr <= len(book):
            drop.add(nr - 1)
            done.append(f"struken nr {nr}" + (f" ({str(c.get('skäl'))[:80]})" if c.get("skäl") else ""))
    if not done:
        return None, []
    new = [r for i, r in enumerate(new) if i not in drop]
    order = {"process": 0, "marknad": 1, "utfall": 2}
    new = sorted(new, key=lambda r: order.get(r["typ"], 0))[:max_rules]
    return new, done
