"""Det levande dokumentet STYRELSEN.md – skrivs om efter varje möte.

Siffrorna fyller koden i (de går inte att hitta på). Policy, teser, bevakning och
lärdomar skriver styrelsen själv. GitHub visar dokumentet snyggt, även i mobilen.
"""
from __future__ import annotations

from .learning import book_md, facit_md

import csv
from pathlib import Path

from .report import kr, pct

STATUS_ICON = {"intakt": "🟢", "försvagad": "🟡", "bruten": "🔴"}
ACTION = {"buy": "KÖP", "sell": "SÄLJ", "hold": "AVVAKTA"}


def chart(history_csv: Path, out_svg: Path, bench_cols: list[tuple[str, str]], start_capital: float) -> bool:
    rows = list(csv.DictReader(history_csv.open())) if history_csv.exists() else []
    if len(rows) < 2:
        return False
    import logging
    from datetime import date as _d

    import matplotlib

    matplotlib.use("Agg")
    logging.getLogger("matplotlib").setLevel(logging.WARNING)
    import matplotlib.dates as mdates
    import matplotlib.pyplot as plt

    dates = [_d.fromisoformat(r["data_date"]) for r in rows]
    fig, ax = plt.subplots(figsize=(8, 3.6), dpi=100)
    # andelsvärde (nav per andel) – insättningar syns inte som uppgång
    ax.plot(dates, [float(r["nav_sek"]) / float(r.get("units") or start_capital / 100) for r in rows],
            lw=2.4, color="#1f6feb", label="Styrelsen")
    colors = ["#8b949e", "#d29922", "#a371f7"]
    for (col, name), c in zip(bench_cols, colors):
        vals = [r.get(col) for r in rows]
        if vals[0] in (None, "") or any(v in (None, "") for v in vals):
            continue
        b0 = float(vals[0])
        ax.plot(dates, [float(v) / b0 * 100 for v in vals], lw=1.4, color=c, label=name)
    ax.axhline(100, color="#d0d7de", lw=0.8)
    ax.set_ylabel("Index (start = 100)")
    ax.legend(frameon=False, fontsize=8, loc="upper left")
    if len(dates) <= 8:
        ax.set_xticks(dates)
    else:
        ax.xaxis.set_major_locator(mdates.AutoDateLocator(maxticks=7))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    ax.tick_params(axis="x", labelsize=8)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    fig.tight_layout()
    out_svg.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_svg, format="svg")
    plt.close(fig)
    return True


def build(pf, *, date: str, data_date: str, nav: float, prev_nav: float | None, bench: list[dict],
          holdings: list[dict], weights: dict, rules: dict, reports_dir: Path, has_chart: bool,
          repo_url: str | None, facit: dict | None = None, shadow: dict | None = None) -> str:
    L = ["# 🏛️ AI-styrelsen – levande dokument", ""]
    L.append(f"_Uppdaterad efter möte {pf.meetings} den {date} (börsdata t.o.m. {data_date}). "
             f"Startade {pf.start_date} med {kr(pf.start_capital_sek)} i fiktiva pengar"
             + (f", därefter {len(pf.deposits)} insättningar – totalt insatt {kr(pf.invested_sek())}" if pf.deposits else "")
             + ". Avkastningen mäts med andelsvärde, som en fond, så insättningar räknas inte som vinst._")
    L.append("")

    # ---------- Läget ----------
    L += ["## 📊 Läget just nu", "", "| | |", "|---|---|",
          f"| **Portföljvärde** | **{kr(nav)}** |",
          f"| Idag | {pct(nav / prev_nav - 1 if prev_nav else None)} |",
          f"| Sedan start | {pct(pf.total_return(nav))} |"]
    for b in bench:
        L.append(f"| {b['name']} sedan start | {pct(b['since_start'])} |")
    if bench and bench[0]["since_start"] is not None:
        L.append(f"| **Styrelsen mot {bench[0]['name']}** | **{pct(pf.total_return(nav) - bench[0]['since_start'])}** |")
    if pf.deposits:
        L.append(f"| Insatt totalt | {kr(pf.invested_sek())} |")
        if shadow and shadow.get("samma_insättningar_i_index_sek"):
            L.append(f"| Samma insättningar i {shadow['index']} | {kr(shadow['samma_insättningar_i_index_sek'])} |")
    L += [f"| Kontanter | {kr(pf.cash_sek)} ({pf.cash_sek / nav:.0%}) |",
          f"| Antal innehav | {len(pf.positions)} |",
          f"| Antal affärer totalt | {len(pf.trades)} (avgifter {kr(sum(t['fee_sek'] for t in pf.trades))}) |",
          f"| AI-kostnad totalt | {pf.total_cost_usd:.2f} USD |", ""]
    if has_chart:
        L += ["![Utveckling](state/utveckling.svg)", ""]

    # ---------- Policy ----------
    L += ["## 🧭 Styrelsens placeringspolicy", ""]
    L.append(pf.policy or "_Ingen policy ännu – skrivs vid första mötet._")
    if pf.policy_history and len(pf.policy_history) > 1:
        L.append("")
        L.append(f"_Policyn har ändrats {len(pf.policy_history) - 1} gång(er). Senaste motivering "
                 f"({pf.policy_history[-1]['date']}): {pf.policy_history[-1].get('motivering') or '–'}_")
    L += ["", f"**Ägarens ramar (spärras i kod):** max {rules['max_position_weight']:.0%} per innehav · "
          f"max {rules['max_orders_per_day']} ordrar per möte · max {rules['max_positions']} innehav · "
          "ingen belåning · ingen blankning · bara instrument styrelsen har data på.", ""]

    # ---------- Innehav ----------
    L += ["## 💼 Innehav och investeringstes", ""]
    if holdings:
        L += ["| Innehav | Vikt | Värde | Resultat | Tes | Säljs om | Status |",
              "|---|---|---|---|---|---|---|"]
        for h in sorted(holdings, key=lambda h: -h["value_sek"]):
            th = pf.theses.get(h["ticker"], {})
            st = th.get("status", "–")
            L.append(f"| **{h['ticker']}** | {h['weight']:.0%} | {kr(h['value_sek'])} | {pct(h['pnl'])} | "
                     f"{_c(th.get('tes', '–'))} | {_c(th.get('sälj_om', '–'))} | {STATUS_ICON.get(st, '')} {st} |")
    else:
        L.append("_Inga innehav – allt ligger i kontanter._")
    L.append("")

    # ---------- Väntande ----------
    L += ["## ⏳ Beslutat, väntar på att genomföras", ""]
    if pf.pending_orders:
        L.append("_Genomförs en timme efter börsens öppning – Stockholm 10:00, USA 16:30 svensk tid – till verklig kurs då. Bokförs samma kväll._")
        L.append("")
        for o in pf.pending_orders:
            th = pf.theses.get(o["ticker"], {})
            L.append(f"- **{ACTION[o['action']]} {o['ticker']}** → målvikt {o['target_weight']:.0%}: {o.get('reason', '')}"
                     + (f"  \n  _Tes:_ {th['tes']} _Säljs om:_ {th.get('sälj_om', '–')}" if th and o["action"] == "buy" else ""))
    else:
        L.append("_Inget väntar._")
    L.append("")

    # ---------- Bevakning ----------
    L += ["## 👀 Bevakningslista", ""]
    if pf.watch:
        for w in pf.watch:
            L.append(f"- **{w['ticker']}** – {w.get('varför', '')} _(sedan {w.get('sedan', '?')})_")
    else:
        L.append("_Tom._")
    if pf.next_followup:
        L += ["", f"**Att följa upp nästa möte:** {pf.next_followup}"]
    L.append("")

    # ---------- Beslutslogg ----------
    L += ["## 📝 Beslutslogg (senaste 40)", "", "| Datum | Beslut | Målvikt | Motivering | Status |",
          "|---|---|---|---|---|"]
    for e in reversed(pf.decision_log[-40:]):
        tw = e.get("target_weight")
        L.append(f"| {e['date']} | {ACTION.get(e['action'], e['action'])} {e.get('ticker') or ''} | "
                 f"{'' if tw is None else f'{tw:.0%}'} | {_c(e.get('reason', ''))} | {_c(e.get('status', ''))} |")
    L.append("")

    # ---------- Lärdomar ----------
    L += ["## 📘 Lärdomsbok", "", "_Styrelsens samlade regler. De följer med till varje möte och "
          "ordföranden skriver om dem när styrelsen lärt sig något nytt._", ""]
    L += book_md(pf.lesson_book, pf.lesson_book_history)
    if pf.audits:
        au = pf.audits[-1]
        L += [f"## 📋 Revisorns senaste rapport ({au['date']})", "", au.get("rapport", ""), ""]
        L += [f"- {x}" for x in au.get("mönster") or []]
        if au.get("till_styrelsen"):
            L += ["", f"**Till styrelsen:** {au['till_styrelsen']}"]
        L.append("")
    L += ["## 🎯 Facit – hur affärerna gått sedan dess", ""]
    L += facit_md(facit)
    L += ["## 💡 Dagliga lärdomar", ""]
    L += [f"- {x['date']}: {x['text']}" for x in reversed(pf.lessons[-20:])] or ["_Inga ännu._"]
    L.append("")

    # ---------- Protokoll ----------
    L += ["## 🗂️ Mötesprotokoll", "", "Fullständiga rapporter med alla siffror och hela diskussionen:", ""]
    files = sorted(reports_dir.glob("*.md"), reverse=True)[:15]
    for f in files:
        L.append(f"- [{f.stem}](reports/{f.name})")
    L += ["", "---", "_Experiment med pappersportfölj – inga riktiga pengar, inte investeringsråd. "
          "Dokumentet skrivs av styrelsen och uppdateras automatiskt._"]
    return "\n".join(L)


def _c(s: str) -> str:
    """Gör text säker i en markdown-tabellcell."""
    return str(s).replace("|", "/").replace("\n", " ")
