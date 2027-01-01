"""Styrelsens lärande: facit på gamla affärer och en lärdomsbok som följer med till varje möte.

Modellen själv tränas aldrig om. Det som utvecklas är styrelsens eget underlag:
- facit():   hur varje genomförd affär har gått sedan dess, i SEK och mot ACWI i SEK,
             med innehavstid och en ärlig bedömning av hur mycket som är brus.
- lärdomsboken: högst rules.max_lessons regler som ordföranden själv underhåller (lägger till,
             slår ihop, skärper, stryker). Inget faller bort bara för att det är gammalt.
"""
from __future__ import annotations

import math
import re
import statistics as st

import numpy as np
import pandas as pd

from .universe import FX_TICKER, currency_of

MAX_RULES = 60   # standard om config saknar rules.max_lessons
MAX_TRADES_SHOWN = 40
# När en regel räknas som belagd (kan ändras i config: lessons)
EVIDENCE = {"min_tickers": 5, "min_new": 3, "min_days": 20, "min_ratio": 2.0, "min_effect": 0.01, "warn_tickers": 3}


# ---------- prövning av reglerna: räknas i kod, aldrig av modellen ----------
# Modellen säger bara om en affär FÖLJDE eller BRÖT en regel. Koden mäter utfallet:
#   bra affär  = köpt aktie slog ACWI, eller såld aktie gick sämre än ACWI, min_days börsdagar senare
#   för        = följde regeln och blev bra, eller bröt den och blev dålig
#   emot       = följde regeln och blev dålig, eller bröt den och blev bra
#   brus       = skillnaden är mindre än min_effect
# En affär är "ny" om styrelsen knöt den till regeln vid beslutet, innan utfallet var känt, och
# regeln då redan hade sin nuvarande lydelse. Allt annat är efterhandsbelägg.
def _cases(x) -> list[str]:
    """Modellens lista med affärer -> ["TICKER ÅÅÅÅ-MM-DD", ...] utan dubbletter."""
    out = []
    for c in x if isinstance(x, list) else []:
        if isinstance(c, dict):
            c = f"{c.get('ticker')} {c.get('datum') or c.get('date')}"
        w = str(c).split()
        if len(w) == 2 and w not in out:
            out.append(w)
    return [" ".join(w) for w in out][:200]


def _merge_cases(old: dict, new: dict) -> dict:
    """Lägger till nya kopplingar. Den första bedömningen av en affär står fast: när utfallet är känt
    går det inte att byta sida på den, och den försvinner aldrig i tysthet."""
    f, b = _cases(old.get("följde")), _cases(old.get("bröt"))
    nf, nb = _cases(new.get("följde")), _cases(new.get("bröt"))
    f2 = f + [c for c in nf if c not in f + b + nb]
    b2 = b + [c for c in nb if c not in f + b + nf]
    return {"följde": f2, "bröt": b2}


def _same_text(a: str, b: str) -> bool:
    """Samma lydelse bortsett från skiljetecken, mellanslag och versaler."""
    return re.findall(r"\w+", str(a).lower()) == re.findall(r"\w+", str(b).lower())


def _grund(new, old) -> str:
    """En placeringsregel kan inte göras om till rutin för att slippa prövas."""
    return "affärer" if old == "affärer" or new != "rutin" else "rutin"


def assign_ids(book: list[dict], archive: list[dict]) -> None:
    """Varje regel får ett fast id (R1, R2 …) som aldrig återanvänds, så att affärer kan knytas till den."""
    n = max([int(r["id"][1:]) for r in book + archive if re.fullmatch(r"R\d+", str(r.get("id")))] or [0])
    for r in book:
        if not r.get("id"):
            n += 1
            r["id"] = f"R{n}"


def tag_rules(book: list[dict], x) -> dict | None:
    """Ordförandens {"följer": [nr], "bryter": [nr]} i ett beslut -> regel-id. Bara placeringsregler."""
    if not isinstance(x, dict):
        return None

    def ids(v):
        out = []
        for n in v if isinstance(v, list) else []:
            try:
                n = int(n)
            except (TypeError, ValueError):
                continue
            if 1 <= n <= len(book) and book[n - 1].get("status") != "rutin" and book[n - 1].get("id"):
                out.append(book[n - 1]["id"])
        return list(dict.fromkeys(out))
    f, b = ids(x.get("följer")), ids(x.get("bryter"))
    res = {"följer": [i for i in f if i not in b], "bryter": [i for i in b if i not in f]}
    return res if res["följer"] or res["bryter"] else None


def measure(trades: list[dict], md, bench: str = "ACWI", ev: dict | None = None) -> int:
    """Fryser utfallet för affärer som blivit min_days börsdagar gamla: mot ACWI i SEK, från stängningen
    på affärsdagen. Samma kursserie i båda ändar, så splittar och utdelningar stör inte."""
    horizon = {**EVIDENCE, **(ev or {})}["min_days"]
    n = 0
    for t in trades:
        if t.get("utfall") or t["ticker"] not in md.close:
            continue
        d0 = pd.Timestamp(t["date"])
        s = md.close[t["ticker"]].dropna()
        before, after = s[s.index <= d0], s[s.index > d0]
        if not len(before) or len(after) < horizon or (d0 - before.index[-1]).days > 7:
            continue
        d1 = str(after.index[horizon - 1].date())
        p0, p1 = (_sek(md, t["ticker"], float(p), d) for p, d in
                  ((before.iloc[-1], t["date"]), (after.iloc[horizon - 1], d1)))
        b0, b1 = (_sek(md, bench, _close_on(md, bench, d), d) for d in (t["date"], d1))
        if not (p0 and p1 and b0 and b1):
            continue
        t["utfall"] = {"börsdagar": horizon, "till": d1, "mot_acwi": _r((p1 / p0) - (b1 / b0))}
        n += 1
    return n


def annotate(book: list[dict], trades: list[dict], date: str, ev: dict | None = None) -> list[dict]:
    """Prövar varje regel mot affärernas utfall (se measure) och sätter status:
    rutin   – räkning, datatolkning och arbetssätt. Gäller direkt och kan inte prövas med affärer.
    hypotes – en placeringsregel som inte är bevisad. Får en varning om utfallen talar emot den.
    belagd  – utfallen stöder regeln i minst min_tickers instrument, varav minst min_new nya, och
              minst min_ratio gånger fler för än emot (totalt och bland de nya).
    Flera affärer i samma instrument räknas som ett instrument."""
    ev = {**EVIDENCE, **(ev or {})}
    real = {f"{t['ticker']} {t['date']}": t for t in trades}
    out = []
    for r in book:
        r = {k: v for k, v in r.items() if k not in ("affärer", "affärer_emot", "mogna_för", "mogna_emot", "varning")}
        r["grund"] = "rutin" if r.get("grund") == "rutin" and r.get("typ") == "process" else "affärer"
        r.setdefault("prövas_från", r.get("sedan") or date)
        if r["grund"] == "rutin":
            out.append({**r, "följde": [], "bröt": [], "status": "rutin", "prövning": None})
            continue
        r["följde"] = [c for c in _cases(r.get("följde")) if c in real]
        r["bröt"] = [c for c in _cases(r.get("bröt")) if c in real]
        rel = {c: (True, False) for c in r["följde"]} | {c: (False, False) for c in r["bröt"]}
        for c, t in real.items():                     # kopplingar från beslutet går före efterhandsbelägg
            tag, rid = t.get("regler") or {}, r.get("id")
            if rid and rid in (tag.get("följer") or []) + (tag.get("bryter") or []):
                rel[c] = (rid in (tag.get("följer") or []), str(t.get("decided") or "") > r["prövas_från"])
        cases, seen = [], {k: set() for k in ("för", "emot", "brus", "väntar", "nya_för", "nya_emot")}
        for c, (followed, new) in sorted(rel.items(), key=lambda x: x[0].split()[1]):
            t, x = real[c], (real[c].get("utfall") or {}).get("mot_acwi")
            if x is None:
                hit = "väntar"
            else:
                v = x * (1 if t["side"] == "buy" else -1) * (1 if followed else -1)
                hit = "för" if v >= ev["min_effect"] else "emot" if v <= -ev["min_effect"] else "brus"
            seen[hit].add(t["ticker"])
            if new and hit in ("för", "emot"):
                seen["nya_" + hit].add(t["ticker"])
            cases.append({"affär": c, "sida": "köp" if t["side"] == "buy" else "sälj", "följde": followed,
                          "ny": new, "mot_acwi": x, "utslag": hit})
        n = {k: len(v) for k, v in seen.items()}
        ok = (n["för"] >= ev["min_tickers"] and n["nya_för"] >= ev["min_new"]
              and n["för"] >= ev["min_ratio"] * n["emot"] and n["nya_för"] >= ev["min_ratio"] * n["nya_emot"])
        r.update(status="belagd" if ok else "hypotes", prövning={**n, "affärer": cases})
        if n["emot"] >= ev["warn_tickers"] and n["emot"] > n["för"]:
            r["varning"] = f"Utfallen talar emot regeln: {n['emot']} instrument emot, {n['för']} för."
        out.append(r)
    return out


def for_board(book: list[dict]) -> list[dict]:
    """Boken som styrelsen ser den: numrerad, med prövningen i siffror men utan varje enskild affär."""
    out = []
    for i, r in enumerate(book, 1):
        x = {"nr": i, **{k: r[k] for k in ("regel", "typ", "belägg", "sedan", "status", "varning") if r.get(k)}}
        if r.get("prövning"):
            x["prövning"] = {k: v for k, v in r["prövning"].items() if k != "affärer"}
        out.append(x)
    return out


def status_text(r: dict) -> str:
    if r.get("status") in (None, "rutin"):
        return r.get("status") or ""
    p = r.get("prövning") or {}
    return (f"{r['status']}, utfall {p.get('för', 0)} för / {p.get('emot', 0)} emot"
            + (f", {p['väntar']} väntar" if p.get("väntar") else "") + (" ⚠️ utfallen talar emot" if r.get("varning") else ""))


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
            "efter_20_dagar_mot_acwi": (t.get("utfall") or {}).get("mot_acwi"),   # fryst, prövar reglerna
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
    by_text = {r["regel"]: r for r in old}
    by_id = {r["id"]: r for r in old if r.get("id")}
    used = set()
    out = []
    for r in rules:
        if isinstance(r, str):
            r = {"regel": r}
        if not isinstance(r, dict) or not str(r.get("regel", "")).strip():
            continue
        txt = str(r["regel"]).strip()
        typ = r.get("typ") if r.get("typ") in ("process", "utfall", "marknad") else "process"
        p = by_id.get(r.get("id")) or by_text.get(txt) or {}
        if p and id(p) in used:          # samma id två gånger: den andra är en ny regel
            p = {}
        used.add(id(p))
        out.append({"id": p.get("id"), "regel": txt, "typ": typ,
                    "belägg": str(r.get("belägg") or p.get("belägg") or "")[:200], "sedan": p.get("sedan", date),
                    # ny lydelse = prövningen på nya affärer börjar om
                    "prövas_från": p.get("prövas_från", p.get("sedan", date)) if p and _same_text(txt, p["regel"]) else date,
                    "grund": _grund(r.get("grund") or p.get("grund"), p.get("grund")), **_merge_cases(p, r)})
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
    assign_ids(new_book, pf.lesson_archive + pf.lesson_book)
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
                            "prövas_från": date, "grund": _grund(c.get("grund"), None), **_merge_cases({}, c)})
                done.append(f"ny: {txt[:80]}")
        elif op.startswith("ändra") and nr and 1 <= nr <= len(book) and (
                txt or c.get("följde") or c.get("bröt") or c.get("grund")):
            old = new[nr - 1]
            same = not txt or _same_text(txt, old["regel"])
            new[nr - 1] = {**old, "regel": txt or old["regel"], "typ": typ or old["typ"],
                           # ny lydelse = prövningen på nya affärer börjar om
                           "prövas_från": old.get("prövas_från", old.get("sedan", date)) if same else date,
                           "grund": _grund(c.get("grund") or old.get("grund"), old.get("grund")), **_merge_cases(old, c),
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
