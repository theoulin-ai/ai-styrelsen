"""Prövningen av lärdomsbokens regler. Kör utan nät och utan nyckel:  python -m tests.test_learning"""
import numpy as np
import pandas as pd

from src import learning as L
from src.data import MarketData

DAYS = pd.bdate_range("2026-12-01", periods=60)
EV = {"min_tickers": 5, "min_new": 3, "min_days": 20, "min_ratio": 2.0, "min_effect": 0.01, "warn_tickers": 3}


def market(**drift):
    """Kurser i SEK-bolag och index; drift = total avkastning per börsdag."""
    c = {k.replace("_", "."): 100 * (1 + v) ** np.arange(60) for k, v in drift.items()}
    c.update({"ACWI": np.full(60, 100.0), "USDSEK=X": np.full(60, 10.0)})
    df = pd.DataFrame(c, index=DAYS)
    return MarketData(close=df, volume=df * 0)


def trade(t, i=5, side="buy", decided=None, **tag):
    d = str(DAYS[i].date())
    return {"ticker": t, "date": d, "side": side, "price": 100, "decided": decided or d, "regler": tag or None}


def rule(**k):
    return {"id": "R1", "regel": "Köp X.", "typ": "process", "grund": "affärer", "sedan": "2026-12-01", **k}


def run(r, trades, md):
    L.measure(trades, md, "ACWI", EV)
    return L.annotate([r], trades, "2027-02-20", EV)[0]


def test_direction():
    md = market(UP_ST=.002, DN_ST=-.002, FLAT_ST=0)
    for side, t, key, want in (("buy", "UP.ST", "följde", "för"), ("buy", "DN.ST", "följde", "emot"),
                               ("buy", "UP.ST", "bröt", "emot"), ("buy", "DN.ST", "bröt", "för"),
                               ("sell", "UP.ST", "följde", "emot"), ("sell", "DN.ST", "följde", "för"),
                               ("buy", "FLAT.ST", "följde", "brus")):
        tr = trade(t, side=side)
        p = run(rule(**{key: [f"{t} {tr['date']}"]}), [tr], md)["prövning"]
        assert p[want] == 1 and p["affärer"][0]["utslag"] == want, (side, t, key, p)


def test_waits_then_freezes():
    md = market(UP_ST=.002)
    tr = trade("UP.ST", i=45)                              # bara 14 börsdagar kvar
    assert run(rule(följde=[f"UP.ST {tr['date']}"]), [tr], md)["prövning"]["väntar"] == 1 and "utfall" not in tr
    tr = trade("UP.ST", i=5)
    assert L.measure([tr], md, "ACWI", EV) == 1
    x = dict(tr["utfall"])
    assert x["till"] == str(DAYS[25].date()) and abs(x["mot_acwi"] - (1.002 ** 20 - 1)) < 1e-4
    assert L.measure([tr], market(UP_ST=-.01), "ACWI", EV) == 0 and tr["utfall"] == x


def test_currency():
    md = market(USA=0)
    md.close["USDSEK=X"] = np.linspace(10, 12, 60)         # både aktien och ACWI i USD: valutan tar ut sig
    tr = trade("USA")
    L.measure([tr], md, "ACWI", EV)
    assert tr["utfall"]["mot_acwi"] == 0
    md = market(SVE_ST=0)
    md.close["USDSEK=X"] = np.linspace(10, 12, 60)         # svensk aktie mot stigande dollar: sämre än ACWI
    tr = trade("SVE.ST")
    L.measure([tr], md, "ACWI", EV)
    assert tr["utfall"]["mot_acwi"] < -.05


def test_belagd_needs_new_trades():
    names = [f"A{i}.ST" for i in range(5)]
    md = market(**{n.replace(".", "_"): .002 for n in names})
    old = [trade(n) for n in names]
    r = run(rule(följde=[f"{t['ticker']} {t['date']}" for t in old]), old, md)
    assert r["status"] == "hypotes" and r["prövning"]["för"] == 5 and r["prövning"]["nya_för"] == 0
    new = [trade(n, följer=["R1"], bryter=[]) for n in names]
    assert run(rule(), new, md)["status"] == "belagd"
    # ny lydelse efter besluten: samma affärer räknas inte längre som nya
    r = run(rule(prövas_från="2026-12-31"), new, md)
    assert r["status"] == "hypotes" and r["prövning"]["för"] == 5
    # affär beslutad samma dag som regeln skrevs är inte ny
    assert run(rule(prövas_från=new[0]["decided"]), new, md)["prövning"]["nya_för"] == 0


def test_same_instrument_counts_once():
    md = market(UP_ST=.002)
    tr = [trade("UP.ST", i=i, följer=["R1"], bryter=[]) for i in range(1, 9)]
    r = run(rule(), tr, md)
    assert r["prövning"]["för"] == 1 and r["status"] == "hypotes"


def test_warning():
    md = market(**{f"D{i}_ST": -.002 for i in range(3)})
    r = run(rule(), [trade(f"D{i}.ST", följer=["R1"], bryter=[]) for i in range(3)], md)
    assert "3 instrument emot" in r["varning"] and r["status"] == "hypotes"
    assert "varning" in L.for_board([r])[0] and "affärer" not in L.for_board([r])[0]["prövning"]


def test_no_gaming():
    old = [rule(följde=["A 2026-12-03"], bröt=[], prövas_från="2026-12-01", status="hypotes")]
    # byta sida på en affär, göra om till rutin eller tappa belägg går inte
    b, _ = L.apply_changes(old, [{"gör": "ändra", "nr": 1, "bröt": ["A 2026-12-03", "B 2026-12-04"], "grund": "rutin"}], "2027-01-05")
    assert b[0]["följde"] == ["A 2026-12-03"] and b[0]["bröt"] == ["B 2026-12-04"] and b[0]["grund"] == "affärer"
    assert b[0]["prövas_från"] == "2026-12-01"
    b = L.apply_book(old, {"regler": [{"id": "R1", "regel": "köp  X", "typ": "process", "grund": "rutin"}]}, "2027-01-05")
    assert b[0]["följde"] == ["A 2026-12-03"] and b[0]["grund"] == "affärer" and b[0]["prövas_från"] == "2026-12-01"
    b = L.apply_book(old, {"regler": [{"id": "R1", "regel": "Köp inte X.", "typ": "process"}]}, "2027-01-05")
    assert b[0]["prövas_från"] == "2027-01-05" and b[0]["sedan"] == "2026-12-01"
    b, _ = L.apply_changes(old, [{"gör": "ändra", "nr": 1, "regel": "Köp inte X."}], "2027-01-05")
    assert b[0]["prövas_från"] == "2027-01-05"
    # samma id två gånger, påhittat id
    b = L.apply_book(old, {"regler": [{"id": "R1", "regel": "a"}, {"id": "R1", "regel": "b"}, {"id": "R77", "regel": "c"}]}, "2027-01-05")
    L.assign_ids(b, [{"id": "R5"}])
    assert [r["id"] for r in b] == ["R1", "R6", "R7"]


def test_tags():
    book = [rule(status="hypotes"), rule(id="R2", status="rutin"), rule(id="R3", status="belagd")]
    assert L.tag_rules(book, {"följer": [1, "3", 2, 9, "x"], "bryter": []}) == {"följer": ["R1", "R3"], "bryter": []}
    assert L.tag_rules(book, {"följer": [1], "bryter": [1]}) is None and L.tag_rules(book, None) is None
    assert L.tag_rules(book, {"följer": 1}) is None


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f()
            print("OK", k)
