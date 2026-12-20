# Teknisk överlämning · AI-styrelsen

Etapp 1 avser webbgränssnittet enligt avsnitt 14 i samarbetsprotokollet 1.1. Det är skilt från pilotens fas 1. Inga anrop till språkmodeller görs av webbappen. Ingen backend, budget, behörighet eller driftsättning har ändrats.

## Leveransens gräns

| Fil | Ansvar |
| --- | --- |
| `docs/next/index.html` | Svenskt dokument, direktlänkar, PWA-metadata, dialog, laddningsläge |
| `docs/next/style.css` | Färger, typografi, brytpunkter, safe-area, dialoger, fokus och reducerad rörelse |
| `docs/next/ui.js` | Formatering, tillstånd, textescaping, ikoner, typografiska symboler, små kursdiagram |
| `docs/next/earth.js` | Statisk Canvas-projektion med lokal kustdata. Ingen extern karttjänst. |
| `docs/next/chart.js` | SVG, punktavläsning, GAV, köp och sälj, zoom, panorering, tangentbord |
| `docs/next/app.js` | Filhämtning, version och hash, routes, sökning, historik och analys |
| `docs/next/manifest.webmanifest`, `assets/` | Eget scope, startadress, ikoner, Inter Variable och licens |
| `example-data/` | Oföränderliga testfiler. Ska ligga utanför repots publicerade katalog. |
| `AI-styrelsen.html` | Separat förhandsvisning med samtliga testfiler och resurser inbäddade |
| `tests/` | Kontroll av källdata, generering av fristående fil och reproducerbara webbläsartester |

Skripten körs i ordning med defer. Distributionen består av statiska filer utan paketinstallation. HTML-filen under next hämtar relativa adresser och behöver HTTPS eller localhost. Den fristående filen öppnas lokalt i en webbläsare som kör JavaScript. En filförhandsvisare som blockerar JavaScript kan bara visa det statiska skalet. Inga filer utanför next behöver skrivas om för att bygga klienten.

## Datakontrakt som prototypen implementerar

Detta är en konkret precisering av FRONTEND_HANDOVER, avsnitt 4. **Version 1.0.0 i testfilerna är ett förslag.** När Claude har fastställt sitt schema ska en adapter ändra filformat, fältnamn och enheter vid datagränsen, om det behövs. Resultat och mått beräknas av testad backendkod. Akta särskilt skillnaden mellan decimalandel och procentenhet i äldre Investment Lab 01.

Alla JSON-objekt i roten har `schema_version`, `snapshot_id` och `data_date`. Den rapporterade börsdagen skrivs som ÅÅÅÅ-MM-DD. Appen kräver semver 1.x.y, samma exakta version och samma id och datum för samtliga laddade filer. `genererad` är null i provet eftersom exakt publiceringstid saknas. Det förväntade produktionsvärdet är en ISO-tidsstämpel med tidszon. Sätt `fixture: false` i produktion.

| Fil under docs/data | Krav |
| --- | --- |
| `manifest.json` | `files` är ett objekt från relativ sökväg till SHA-256 av respektive JSON-fils exakta byte, 64 tecken gemena hex. Ingen post för manifestet självt. |
| `overview.json` | `meta`, `kpi`, `bench`, `bench_since`, `holdings`, `market`, `pending`, `sentiment`, `rules` enligt nuvarande export. Därutöver fälten nedan. |
| `trades.json` | `trades[]` i stigande bokföringsordning med fälten från överlämningen. `partial` anger utdrag. Hel historik föredras. Provet har samtliga 21 affärer. |
| `instruments/TICKER.json` | `ticker`, `name`, `position`, `charts`, `fund`, `analys`, `thesis`, `note`, `signal` och eventuellt `candidate`. En fil per sökbar ticker. Enskilda objekt får vara null. |

### Fält i översikten

- `meta.date` avser rapportdatum, `meta.data_date` börsdatum. `kpi.ret` och `bench_since[i]` är andelar, exempelvis 0,0064 för 0,64 %. `bench_since` hör till samma ordning som `bench`. `kpi.shadow` är passiv ACWI med samma insättningar. Den har ingen koppling till GPT.
- `performance.unit` är `fraction_since_start`. `performance.points[]` innehåller `d` för börsdag, `run` för körningsdag, `v.nav` och `v[bench.t]` för andelar sedan gemensam start. `performance.n` är antal historikrader, `date_count` antal unika börsdatum. Separata rader på samma datum behålls. Tidsaxeln använder lika avstånd mellan observationer. Kurvan bryts vid null. Den råa `history` med andelsvärde och separata indexnivåer finns med för spårbarhet. Webbappen normaliserar aldrig dessa serier själv.
- `allocation[]` har `id`, `label`, `tickers[]`, `w` och `v`. Vikten är andel av NAV och beloppet är SEK. Kontanter har `id=cash`. Håll gruppordningen stabil för konsekventa färger. Ungefärliga summor visas med respekt för källans avrundning. ETF:er saknar genomlysning.
- `instruments` är en uppslagstabell från ticker till namn för alla instrument med egen fil. `holdings[]` anger även `name`, `position` och `thesis_status`. `position` behöver valuta, GAV, andelar, värde vid anskaffning, senast och valutakurs enligt överlämningen. En kurs och dess datum måste avse samma underlag.
- `metrics.excess_acwi_pp` avser procentenheter. `metrics.after_ai_cost_ret` är en andel eller null. `volatility`, `sharpe` och `drawdown` under `metrics` är objekt med `value`, `n`, `tillräckligt`. Tröskelvärden och vilka observationer som ingår ägs av backend. En kvot eller statistisk serie kräver ett verifierat n och uttryckligt tillräckligt underlag för visning.
- `status.last_meeting`, `status.next_meeting`, `status.run_status`, `status.tier` och `status.mode` kommer från körningen. För nästa möte väntas en svensk presentation med tidszon eller null. `latest` innehåller `date`, `number`, `summary` och `next` från ordföranden. Fullständiga möten laddas aldrig på startsidan.
- `pending[]` är beslut utan genomförande. Använd aldrig en order som om den redan hade fått kurs eller flyttat kapital. Senaste orderns motivering kan avvika från en äldre tes.

### Instrument och tid

Dagliga kurser är `d0 + do[i]` i UTC-kalenderdagar med värdet `dv[i]`. Halvtimmar är `i0` i Unixsekunder plus `io[i]` i minuter med `iv[i]`. Tider visas i Europe/Stockholm. En vecka visar de fem senaste handelssessionerna, en månad upp till 23 sessioner. Längre perioder använder publicerade dagskurser. Ett år och längre visas när historiken täcker perioden med en mindre tolerans för helgdagar. Serier med kortare historik får färre omfång.

GAV är källans genomsnittliga köppris i handelsvalutan. Avkastningen i SEK kan påverkas av valuta och avgifter. Halvtimmesstapeln och officiell stängningskurs kan ha olika värden. Markörerna använder affärens pris och närmast föregående tidsstämpel på handelsdagen. De representerar händelser och används aldrig för att räkna om kurvan. Dag för dag visar affärer för vald kalenderdag. Synkronisering med en specifik körning kräver framtida händelse-id.

## Laddning och fel

Manifestet begärs med omvalidering. Datafiler använder hash i frågesträngen. En HTTP-fil måste passera Web Crypto-kontroll, JSON-tolkning och versionskontroll. En ogiltig hash eller ett nytt id ger ett läsbart fel. Klienten hämtar aldrig en dold reservrapport. På ett sådant fel kan det krävas en full omladdning för att hämta nytt manifest. Hasharna skyddar mot sammanblandade publiceringar. De är ingen separat signatur av utgivaren.

Instrument och affärslista hämtas vid behov och återanvänds i minnet. En äldre hämtning får inte skriva över en ny route. Data renderas som escapad text, bland annat texter från modeller. Globala sökresultat använder den lokala katalogen. Inga nätanrop till externa typsnitt, analysverktyg, tracker, modell eller handelstjänst. Ingen lagring i cookies eller localStorage. Ingen service worker registreras, för att undvika att en gammal rapport presenteras efter nästa publicering. Offlineversionen är en separat fil.

## Identifierade källskillnader

1. Två rader har börsdatum 1 december 2026. Den första anger indexbasen som reproducerar `bench_since`. Den äldre mallen ersätter första raden vid dubletter och baserar sedan om den valda perioden. Därför kan dess kurva skilja sig från det publicerade slutmåttet. Båda raderna bevaras i provet.
2. De oavrundade serierna ger 0,93 procentenheters skillnad när differensen avrundas sist. Redan avrundade 0,64 och −0,28 ger 0,92. Besluta om en konsekvent precisionsregel i backend. Det nya förslaget använder oavrundade observationer.
3. `XACT-OMXS30.ST` har region ETF men flaggas som aktie under fund. Klassificeringen följer innehavslistan i provet. Be backend leverera auktoritativ `instrument_type` för alla värdepapper.
4. Rapporten 19 december använder kurser till 18 december. En revisionsberättelse av den 20 december nämner ett annat värde. Portföljvyn läser endast sina publicerade siffror från rapportens sammanhängande översikt.
5. Ingen API-kostnadsjusterad kurva, nästa bekräftade mötestid, aktuell driftstatus, riskmått per observation eller GPT-prestation har fyllts i. Komponenten för saldot visar endast rapportens egen uppskattning.
