# Testprotokoll · etapp 1

**Körning 20 december 2026. Chrome i isolerad miljö. 567 kontroller, 0 fel.**

Antalet avser automatiska kontroller i en sammanhängande webbläsarkörning med upprepningar för vyer och storlekar. Mätning av fysisk hårdvara ingår inte. Källkontroller i Python, syntaxkontroller och manuell visuell granskning tillkommer.

## Resultat

| Område | Test | Utfall |
| --- | --- | --- |
| Responsivitet | 320, 360, 375, 390, 430, 650, 768, 850, 900, 1 024, 1 280, 1 440, 1 920 CSS-px. Översikt, portfölj, marknad, affärer och MU. | Godkänt i samtliga 65 kombinationer |
| Mobil interaktion | Synliga primärkontroller och länkar i huvudvyer vid bredder upp till 430 px. Kontroll av mått, varning och tabellbredd. | Inga kvarvarande avvikelser i dessa kontroller |
| Instrument | 26 tickerfiler öppnades på 390 px. Kursdiagram, tes, nyckeltal och analys eller angiven datalucka. | 26 av 26 |
| Graf | Period, val och borttagning av index, datum med samma börsdag, pilar, Home, End, Escape, zoom, tabell | Godkänt |
| Händelser | Dag för dag, markör för MU, HRB:s försäljning, grupp för globala ETF:er, order, senaste möte och API-varning | Godkänt |
| Register | 13 innehav, 3 ETF:er, 21 affärer varav 3 sälj, sortering, instrumentnamn utan diakritik, filter och tom sökning | Godkänt |
| Laddning | En manifesthämtning och en översikt. Inga instrument eller affärer vid första visningen. Alla observerade anrop till samma ursprung. | Godkänt |
| Fristående HTML | Översikt och VT öppnade utan externa HTTP-resursanrop från dokumentet | Godkänt |
| Fel och dataluckor | Främmande huvudversion, felaktig JSON, HTTP 404, felaktig hash, annan rapportversion, null, tom lista, saknad kurspunkt och väntande svar | 9 av 9 |
| Skriptfel | Händelser för error och unhandledrejection under huvudsviten | Inga rapporterade |
| Filkontroll | SHA-256 och versioner för 28 JSON-filer, ikonformat, PWA-scope, inbäddade resurser och storlek | Godkänt |

### Visuell granskning och iteration

Översikten granskades på desktop och parallellt i 390 och 320 px. Vid 320 px behövde datum och glob mer avstånd. Smala rader prioriterar nu ticker och visar namnet under. Instrumentet skiljer stängning från sista halvtimmesnotering. På mellanbredder gick prisfältet i sidospalten utanför raden. Det visas nu i affärsdetaljen. Den smala länken till affärerna och pilen i tabellraden korrigerades före omtest. Förstorad kurva granskades med musdrag i båda riktningarna. Den undre minigrafen fyller nu reglagets bredd och dess handtag har större tryckytor.

De sju JPEG-bilderna är webbläsarens egna skärmbilder. Rullningslisten doldes i bildramarna för att ge samma innehållsbredd som vid överlagrade rullningslister. Ingen mockup eller genererad finansgraf har använts. En extra nätverkshämtning som upptäcktes efter bildgranskningen togs bort före den sista körningen.

### Dataverifiering

Källan fixerades till angiven git-version. Provexporten kontrollerar rader och värden i historikfilen, transaktioner och positionsantal i portföljfilen, samtliga fyra slutvärden, baspunkt, kronologi och fördelning. Den jämför också senaste positionens kurs med varje innehavs sista dagskurs. Det finns 22 603 dagsvärden och 7 263 halvtimmesvärden. Samma export kördes två gånger med byte-identiskt resultat. Källans 15 rader täcker 14 olika börsdatum. De är inte 15 oberoende prognoser.

### Prestanda

| Resurs | Storlek |
| --- | ---: |
| Publicerad äldre HTML vid hämtningen, före komprimering | 1 372 078 byte |
| Ny startvy, före komprimering, exklusive typsnitt | 166 886 byte |
| Ny startvy, gzip per fil, exklusive typsnitt | 53 311 byte |
| Lokalt WOFF2-typsnitt | 48 444 byte |
| Manifest och översiktsdata före komprimering, redan ingående i startvyn | 24 515 byte |
| Komplett fristående HTML med alla instrument | 664 556 byte |

Startvyn mäts med gzip nivå 9 på varje fil för sig, inklusive PWA-manifest och SVG-ikon. Ingen simulering av GitHub Pages komprimeringsinställningar eller HTTP-huvuden. Den stora fristående filen följer med för lokal visning och publiceras aldrig som startsida.

Vid 390 px blev värdet och SVG-kurvan tillgängliga efter 237 respektive 238 ms i två lokala mätningar. Klockan startades när testramen fick sin adress. En följd av 120 syntetiska pekarförflyttningar nådde alla 15 punkter. I separat test tog en synkron uppdatering inklusive layout 0,50 ms i median och 0,90 ms vid p95. Webbläsarens bildklocka gav medianintervallet 833,1 ms i vila och 1 016,4 ms vid förflyttning. Den mätningen är för långsam för att verifiera 60 bilder per sekund. Värdena gäller enbart testmiljön.

## Reproducera

Öppna en terminal i det uppackade paketets rot. Använd en ny katalog utanför ett eventuellt GitHub-repo. Python 3.10+ räcker för dessa steg.

```bash
python3 tests/verify.py
python3 tests/stage.py ../styrelsen-lokal
python3 -m http.server 8080 --bind 127.0.0.1 --directory ../styrelsen-lokal
```

- Öppna [appen](http://127.0.0.1:8080/next/), [den visuella jämförelsen](http://127.0.0.1:8080/), [testsviten](http://127.0.0.1:8080/test.html) eller [tidmätningen](http://127.0.0.1:8080/performance.html). Låt testfliken vara i förgrunden tills den visar SLUT.
- Syntax kan kontrolleras med `node --check docs/next/app.js` och samma kommando för övriga JS-filer. Node behövs inte för webbappen.
- Valfritt kan källexporten upprepas med `python3 tests/export_fixture.py /sökväg/till/källversion ../nytt-prov` följt av `diff -rq example-data ../nytt-prov`. Verktyget godtar endast den dokumenterade källversionen. Det saknar koppling till driftsättningen.
- `python3 tests/standalone.py` bygger om den lokala HTML-filen från de bifogade testfilerna. Kör efter en ändring av klienten.

## Återstår före publicering

- Prova riktiga Safari och hemskärmsläge på iPhone med skärmurtag, tangentbord, liggande läge, VoiceOver, större text och reducerad rörelse. Kontrollera att drag i grafen fungerar tillsammans med vertikal rullning. Fullständig WCAG-granskning och WebKit-prov är inte utförda.
- Mät första läsbara vy på verklig 4G med kall cache, GitHub Pages och aktuell rapport. Varken målet 1,5 s på 4G eller 60 FPS på telefon är bekräftat.
- Kontrollera den blivande produktionsbackendens kontrakt, cachebyte, avbrutna hämtningar och driftstatus. De nio felfallen är isolerade testfall. Autentisk drift med en ny publicering under en öppen session har inte provats.
- Testa kommande insättning, många handelsdagar, handelsstopp, split, längre historik och eventuella nya valutor mot backendens egna testfall. Inga sådana utfall har fabricerats för den här leveransen.
