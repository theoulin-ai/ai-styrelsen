"""Dagsrapporten (fullständig, sparas i reports/) och en kort version till mobilen."""
from __future__ import annotations


import logging
import os
import smtplib
from email.message import EmailMessage

import requests

log = logging.getLogger(__name__)
ACTION = {"buy": "KÖP", "sell": "SÄLJ"}
SIGNAL = {"positiv": "🟢", "neutral": "⚪", "negativ": "🔴"}


def pct(x) -> str:
    try:
        return f"{float(x):+.1%}".replace(".", ",")
    except (TypeError, ValueError):
        return "–"


def kr(x: float) -> str:
    return f"{x:,.0f} kr".replace(",", " ")


def _c(s) -> str:
    return str(s if s is not None else "–").replace("|", "/").replace("\n", " ")


def build_full(*, date, data_date, nav, start, prev_nav, bench, market, minutes, fills, approved,
               rejected, holdings, cand_table, pf, cost_usd, n_universe, facit=None, deposits_now=(), shadow=None) -> str:
    chair, sent, briefs = minutes.get("chair", {}), minutes.get("sentiment", {}), minutes.get("analyst", {})
    mt = minutes.get("möte") or {}
    kind = mt.get("typ") or "ordinarie"
    L = [f"# {'Styrelsemöte' if kind == 'ordinarie' else 'Extramöte'} {date}",
         f"_Börsdata t.o.m. {data_date} · möte nr {pf.meetings} · {mt.get('steg', '')}_", ""]
    if kind != "ordinarie":
        L += [f"**Varför extramöte:** {kind.replace('extra – ', '')}", ""]

    L += ["## 1. Läget", "", "| | |", "|---|---|",
          f"| Portföljvärde | **{kr(nav)}** |",
          f"| Idag | {pct(nav / prev_nav - 1 if prev_nav else None)} |",
          f"| Sedan start (andelsvärde) | {pct(pf.total_return(nav))} |"]
    for b in bench:
        L.append(f"| {b['name']} sedan start | {pct(b['since_start'])} |")
    for d in deposits_now:
        L.append(f"| 💰 Insättning idag | +{kr(d['amount_sek'])} (andelsvärde {d['unit_value']:.2f}) |")
    if shadow and shadow.get("insatt_sek") != round(start):
        L.append(f"| Insatt totalt | {kr(shadow['insatt_sek'])} |")
        if shadow.get("samma_insättningar_i_index_sek"):
            L.append(f"| Samma insättningar i {shadow['index']} | {kr(shadow['samma_insättningar_i_index_sek'])} |")
    L += [f"| Kontanter | {kr(pf.cash_sek)} ({pf.cash_sek / nav:.0%}) |", ""]

    L += ["## 2. Marknaden", "", "| | Senast | 1 dag | 1 mån |", "|---|---|---|---|"]
    for name, v in market.items():
        L.append(f"| {name} | {v['senast']} | {pct(v['1d'])} | {pct(v['1m'])} |")
    L += ["", f"**Stämning (sentiment): {sent.get('läge', '–')}.** {sent.get('marknad', '')}", ""]

    L += ["## 3. Ordförandens sammanfattning", "", chair.get("summary", ""), ""]
    if chair.get("svar_till_ägaren") and pf.owner_qa:
        L += ["## Svar till ägaren", "", f"**Fråga:** {pf.owner_qa[-1]['fråga']}", "",
              f"**Styrelsen:** {chair['svar_till_ägaren']}", ""]
    L += ["## 4. Beslut", ""]
    if approved:
        for d in approved:
            L.append(f"- **{ACTION[d['action']]} {d['ticker']}** → målvikt {d['target_weight']:.0%}. {d.get('reason', '')}")
        L.append("- _Genomförs idag en timme efter börsens öppning (Stockholm 10:00, USA 16:30 svensk tid) till verklig kurs. Bokförs ikväll._")
    else:
        L.append("- Inga affärer – styrelsen avvaktar.")
    for r in rejected:
        L.append(f"- ⛔ Spärrat av ägarens ramar: {r}")
    if chair.get("policy"):
        L += ["", f"**Ny/ändrad placeringspolicy:** {chair['policy']}",
              f"_Motivering:_ {chair.get('policy_motivering') or '–'}"]
    if chair.get("lesson"):
        L += ["", f"**Lärdom:** {chair['lesson']}"]
    if chair.get("next"):
        L += [f"**Följs upp nästa möte:** {chair['next']}"]
    h = pf.lesson_book_history[-1] if pf.lesson_book_history else None
    if h and h["date"] == date:
        L += ["", f"**Lärdomsboken ändrad ({h['antal']} regler):** {h['ändring']}"]
    L.append("")

    if fills:
        L += ["## 5. Genomförda affärer sedan förra mötet", "",
              "| Affär | När | Antal | Kurs | Belopp | Avgift |", "|---|---|---|---|---|---|"]
        for f in fills:
            if f.get("status") == "fylld":
                L.append(f"| {ACTION[f['side']]} {f['ticker']} | {f['date']} {f.get('time', '')} | {f['shares']} | "
                         f"{f['price']} {f['currency']}{'' if f.get('price_source', 'minutdata') == 'minutdata' else ' (' + f['price_source'] + ')'} | "
                         f"{kr(f['value_sek'])} | {kr(f['fee_sek'])} |")
            else:
                L.append(f"| {ACTION.get(f['action'], '')} {f['ticker']} | – | – | – | {f['status']} | – |")
        L.append("")

    L += ["## 6. Innehav", ""]
    if holdings:
        L += ["| Innehav | Vikt | Värde | Resultat | 1 dag | 1 mån | Analytiker | Tes-status |",
              "|---|---|---|---|---|---|---|---|"]
        for h in sorted(holdings, key=lambda x: -x["värde_sek"]):
            b, th = briefs.get(h["ticker"], {}), pf.theses.get(h["ticker"], {})
            L.append(f"| **{h['ticker']}** | {h['vikt']:.0%} | {kr(h['värde_sek'])} | {pct(h['resultat'])} | "
                     f"{pct(h['ret_1d'])} | {pct(h['ret_1m'])} | {SIGNAL.get(b.get('signal'), '')} {_c(b.get('text'))} | "
                     f"{_c(th.get('status'))} |")
    else:
        L.append("_Inga innehav._")
    L.append("")

    L += [f"## 7. Kandidater ({len(cand_table)} av {n_universe} granskade)", "",
          "| Ticker | Region | Varför vald | 1 dag | 1 mån | 12 mån | vs 200d | Volatilitet | Analytiker |",
          "|---|---|---|---|---|---|---|---|---|"]
    for c in cand_table:
        b = briefs.get(c["ticker"], {})
        L.append(f"| **{c['ticker']}** | {c['region']} | {c['varför_vald']} | {pct(c['ret_1d'])} | {pct(c['ret_1m'])} | "
                 f"{pct(c['ret_12m'])} | {pct(c['vs_sma200'])} | {pct(c['vol_ann'])} | "
                 f"{SIGNAL.get(b.get('signal'), '')} {_c(b.get('text'))} |")
    L.append("")

    inst = sent.get("instrument") or {}
    if inst:
        L += ["### Stämning per instrument", ""] + [f"- **{k}:** {v}" for k, v in inst.items()] + [""]

    sp = minutes.get("spanare") or {}
    if sp.get("läge") is not None:
        L += ["## 8. 🔭 Omvärldsspanaren", "", str(sp.get("läge") or ""), ""]
        pres = [p for p in sp.get("förslag") or [] if p.get("status") == "presenteras"]
        rest = [p for p in sp.get("förslag") or [] if p.get("status") != "presenteras"]
        if pres:
            L += ["**Presenteras för styrelsen:**", ""]
            L += [f"- **{p['ticker']}** – {p['tema']}. {p.get('presentation', '')}" for p in pres]
            L.append("")
        st = minutes.get("spanarens_förslag") or {}
        if st:
            W = {"köp": "🟢 köp", "avstå": "🔴 avstå", "bevaka": "👀 bevaka"}
            cell = lambda v: W.get(v.get("ställning"), "⚠️ " + str(v.get("ställning") or "–"))   # noqa: E731
            L += ["**Styrelsens ställningstaganden:**", "",
                  "| Kandidat | 🐂 Bull | 🐻 Bear | 🛡️ Risk | Ordföranden |", "|---|---|---|---|---|"]
            L += [f"| **{t}** | {cell(r['bull'])} | {cell(r['bear'])} | {cell(r['risk'])} | **{cell(r['ordförande'])}** |"
                  for t, r in st.items()]
            L.append("")
            for t, r in st.items():
                why = [f"{n}: {_c(r[k].get('motivering'))}" for k, n in
                       (("ordförande", "Ordföranden"), ("bull", "Bull"), ("bear", "Bear"), ("risk", "Risk"))
                       if r[k].get("motivering")]
                if why:
                    L.append(f"- **{t}** – " + " · ".join(why))
            L.append("")
        if rest:
            L += ["**Granskade men inte presenterade:**", ""]
            L += [f"- {p['ticker']} ({p['tema']}): {p.get('status', '')}" for p in rest]
            L.append("")
        if not pres and not rest:
            L += ["_Inga kandidater idag._", ""]
        for n in sp.get("spärrade") or []:
            L.append(f"- ⛔ {n}")
        th = [t for t in (sp.get("teman") or []) if isinstance(t, dict)]
        if th:
            L += ["", "| Tema | Behov | Status | Tickers |", "|---|---|---|---|"]
            L += [f"| {_c(t.get('tema'))} | {_c(t.get('behov'))} | {_c(t.get('status'))} | {_c(', '.join(t.get('tickers') or []))} |"
                  for t in th]
        src = sp.get("nyhetskällor") or {}
        if src:
            L += ["", "_Nyhetskällor: " + ", ".join(f"{k} {v}" for k, v in src.items()) + "_"]
        L.append("")
    L += ["## 9. Styrelsediskussionen", ""]
    for role, label in (("bull", "🐂 Bull"), ("bear", "🐻 Bear"), ("risk", "🛡️ Riskansvarig")):
        L += [f"### {label}", "", str(minutes.get(role, "")), ""]
    L += ["---", f"_Kostnad för mötet: ca {cost_usd:.2f} USD. Fullständigt protokoll i JSON: logs/{date}.json_"]
    return "\n".join(L)


def build_short(*, date, nav, ret, prev_nav, bench, approved, fills, chair, repo_url, site_url=None, deposits_now=()) -> str:
    L = [f"🏛️ AI-styrelsen {date}",
         f"Portfölj: {kr(nav)} ({pct(nav / prev_nav - 1 if prev_nav else None)} idag, {pct(ret)} totalt)"]
    for d in deposits_now:
        L.append(f"💰 Insättning: +{kr(d['amount_sek'])} till kassan")
    if bench and bench[0]["since_start"] is not None:
        L.append(f"Mot {bench[0]['name']}: {pct(ret - bench[0]['since_start'])}")
    done = [f for f in fills if f.get("status") == "fylld"]
    if done:
        L.append("Genomfört: " + ", ".join(f"{ACTION[f['side']]} {f['ticker']}" for f in done))
    L.append("")
    L.append(chair.get("summary", ""))
    if chair.get("svar_till_ägaren"):
        L += ["", "💬 Svar till dig: " + chair["svar_till_ägaren"]]
    L.append("")
    L += [f"➡️ {ACTION[d['action']]} {d['ticker']} → {d['target_weight']:.0%}: {d.get('reason', '')}" for d in approved] \
        or ["➡️ Inga affärer idag."]
    if site_url:
        L += ["", f"🏛️ Styrelsens sida: {site_url}"]
    if repo_url:
        L += ([] if site_url else [""]) + [f"📘 Levande dokument (text): {repo_url}/blob/main/STYRELSEN.md",
              f"📄 Hela rapporten: {repo_url}/blob/main/reports/{date}.md"]
    return "\n".join(L)


def push(title: str, text: str, click_url: str | None = None, important: bool = False) -> None:
    """Pushnotis via ntfy (ingen inloggning, inget konto – ämnesnamnet fungerar som lösenord)."""
    topic = (os.getenv("NTFY_TOPIC") or "").strip()
    if not topic:
        return
    body = {"topic": topic, "title": title, "message": text[:3800], "tags": ["chart_with_upwards_trend"],
            "priority": 4 if important else 3}
    if click_url:
        body["click"] = click_url
    try:
        requests.post("https://ntfy.sh/", json=body, timeout=30).raise_for_status()
        log.info("Pushnotis skickad (ntfy)")
    except Exception as e:  # noqa: BLE001
        log.error("ntfy misslyckades: %s", e)


def send(short: str, full: str, subject: str) -> None:
    tok, chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if tok and chat:
        try:
            for i in range(0, len(short), 3900):  # Telegram tar max 4096 tecken
                requests.post(f"https://api.telegram.org/bot{tok}/sendMessage",
                              json={"chat_id": chat, "text": short[i : i + 3900],
                                    "disable_web_page_preview": True}, timeout=30).raise_for_status()
            log.info("Skickat via Telegram")
        except Exception as e:  # noqa: BLE001
            log.error("Telegram misslyckades: %s", e)

    host, user, pw, to = (os.getenv(k) for k in ("SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD", "REPORT_EMAIL_TO"))
    if host and user and pw and to:
        try:
            msg = EmailMessage()
            msg["Subject"], msg["From"], msg["To"] = subject, user, to
            msg.set_content(short + "\n\n" + "=" * 40 + "\n\n" + full)
            with smtplib.SMTP_SSL(host, int(os.getenv("SMTP_PORT") or 465)) as s:
                s.login(user, pw)
                s.send_message(msg)
            log.info("Skickat via e-post")
        except Exception as e:  # noqa: BLE001
            log.error("E-post misslyckades: %s", e)
