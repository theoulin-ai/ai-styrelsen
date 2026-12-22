# Granskning av AI-styrelsen · etapp 2 och 3

**22 december 2026 · Slutkörning i Chrome · 2 019 kontroller, 0 fel**

Underlag och metod finns i `DATAKONTRAKT.md`. Testerna gäller den frysta versionen. De omfattar läsning, interaktion och presentation. De validerar varken finansiella påståenden i mötestexterna eller investeringsmotorn.

## Omfattning

| Område | Kontroller och iakttagelser |
| --- | --- |
| Layout | 18 vyer i var och en av 15 bredder. Alla 270 kombinationer kontrollerades. Rätt inre bredd, sidbredd, överflöde i utvalda paneler och grafytor, rubrik mot reglage, märkning och ogiltiga värden. Vid högst 430 px kontrollerades synliga knappar, länkar, fristående inmatningsfält och expanderbara rubriker mot 44 × 44 CSS-pixlar. |
| Styrelserum | Samtliga 15 möten. Öppning av 91 rollinlägg på rätt datum, kontroll av vald roll och sju fullständiga dialoglayouter på 390 px. Växling mellan bord och arbetsgång, uppdrag, Bull mot Bear, risk och återgång. Spanaren deltar i ett av dessa möten. Revisorn behandlas separat. |
| Beslut | Alla 24 beslut. Motivering, fem expanderbara steg, fritextsökning, filtrering, noll träffar, rensning, länk från affär och utfall där facit finns. Två beslut om att avvakta saknar affär. Försäljningen av CBSH bokfördes 21 december, efter grafens sista kursdag. Utfallsfältet ska vara tomt. |
| Minne | 16 gällande regler, 14 arkiverade, sju teman. Filtrering på datum i belägg, sökning, expansion, dagbok och revisorns rapport. |
| Forskning | Växling till serien efter AI-kostnad, navigering med tangentbord, förstoring, två intervallreglage, tabell med alla observationer, definitioner och pilotmetod. Pilotens resultat saknas i källan. |
| System | Alla nio noder, koppling till källkod, val av körning i kostnadsgrafen, detaljvy och kostnadssteg. |
| Tidigare vyer | Översikt, portfölj, affärer, marknad och instrumentet MU ingår i breddmatrisen. Översiktens dubbla datum, förklaringen i dialogen och indexväljarens värde vid grafens slut har egna tester. |
| Fristående HTML | Alla 18 vyer öppnades efter inläsning av en enda fil. Inga ytterligare HTTP-resurser begärdes av appen. Manuellt öppnade källänkar går till det publika repot. |
| Körfel | Inga fångade skriptfel eller obehandlade avvisade anrop i ordinarie flödet. |

Bredder i CSS-pixlar var **320, 360, 375, 390, 430, 640, 650, 768, 820, 850, 900, 1 024, 1 280, 1 440 och 1 920**. Provytan var 844 px hög under 500 px och annars 980 px hög vid breddprovet. Mobilbilderna visar flera oberoende responsiva visningsytor bredvid varandra. Den bifogade huvudbilden för mobil visar tre vyer vid 390 × 844.

## Datatillstånd

Tio separata prov med lokalt ersatta svar i en testyta. Inga ändrade provvärden ingår i appens data.

1. Fel huvudversion i manifestet.
2. Ogiltig JSON med korrekt kontrollsumma.
3. Fil som returnerar HTTP 404.
4. Fil med fel kontrollsumma.
5. Rapport med avvikande versions-id.
6. Fel mötesdatum i ett i övrigt giltigt protokoll.
7. Beslut som pekar på möten som saknas.
8. Giltig tom utgåva där både möten och beslut saknas.
9. För litet effektivt underlag. Båda modellernas Brier-värden hålls tillbaka.
10. Uteblivet svar med synligt laddningstillstånd. Provet kontrollerar vänteläget, inte hela tidsgränsen.

Fel i de sju första fallen ska stoppa vyn och erbjuda nytt försök. Ett tomt arkiv ska förklaras utan felmeddelande. Grundfallet i den publicerade datautgåvan saknar pilotmätningar och behandlas separat.

## Proveniens och paketering

- `python3 tests/verify.py SÖKVÄG_TILL_KÄLLKOPIAN` kontrollerade samtliga 48 filer mot manifest, schema, datum och rapport-id. De 28 oförändrade filerna jämfördes byte för byte. Även protokoll, rapportlänkar och hänvisningar till källkod kontrollerades.
- 633 analysnoteringar, 22 unika affärer och 21 entydiga utfall. Kontroll mot originalets facit, inklusive instrument, affärssida och dag. Inga beräknade ersättningsvärden för luckor.
- `tests/fixture.py` gav en byteidentisk ny export vid omkörning i separat katalog. `tests/standalone.py` kontrollerade hash före inbäddning. Den inbäddade datamängden matchar JSON-filerna.
- Alla sex JavaScript-filer syntaxkontrollerades med Node 24.24. Python 3.12.16 användes för filproven. Klienten behöver ingen Node-miljö. Kontroll av PWA-sökvägar, ikoner, inbäddat typsnitt, vanliga nyckelmönster och externa resurslänkar genomfördes. Mönsterkontrollen ersätter inte granskning av framtida exporter.
- ZIP-paketet packades upp i en ny katalog. Samtliga 86 filer matchade arbetskopian och kontrollsummorna verifierades. Den lätta JSON-överlämningen återskapade 78 filer byte för byte från JSON och den fixerade källversionen, inklusive den fristående HTML-filen. De sju skärmbilderna finns i det fullständiga paketet som har en egen lista över kontrollsummor. Kontrollera alltid den nya integrationen igen.

## Storlek och svarstid

| Första öppning | Gzip, byte |
| --- | ---: |
| HTML, JavaScript och CSS | 78 333 |
| Manifest och översiktsdata | 11 124 |
| Översikt totalt | 89 457 |
| Mötesindex, beslut och möte 15 utöver basen | 23 855 |
| Styrelserum totalt | **113 312** |

Filer komprimerade var för sig med gzip på nivå 9. Lokalt WOFF2-typsnitt på 48 444 byte, ikoner och HTTP-överföring ligger utanför storleksmålet 150 kB. Styrelserummet läste fem lokala JSON-filer, varav ett protokoll. Den portabla HTML-filen innehåller i stället alla data och är 1 730 584 byte.

I ett lokalt 390 px-prov av slutversionen tog det 2 314 ms från start av provytan till att rollerna kunde avläsas efter en bildruta. Tidigare körningar gav 1 358–1 366 ms. Webbläsaren växlade mellan ungefär 17 och 1 016 ms per bildruta även i vila. Mätningen inkluderar väntan på bildrutor och varierande belastning. Målet om 1,5 sekunder på 4G är därför **inte verifierat**. Ett test i Safari med tömd cache behövs.

| Operation i slutkörningen | Median | 95:e percentil |
| --- | ---: | ---: |
| 35 rollval inklusive synkron layout | 3,00 ms | 4,10 ms |
| 120 simulerade pekarförflyttningar i forskningsgrafen inklusive synkron layout | 0,50 ms | 0,80 ms |

Tiderna mäter hantering och layout. I ett separat svep med en rörelse per bildruta nåddes alla 15 punkter med 120 simulerade rörelser. Medianintervallet var 1 016,4 ms mellan bildrutorna, samma som i vila. Fysisk pekrespons och 60 bilder per sekund kan inte härledas ur de mätningarna.

## Vad iterationerna rättade

- Smala reglage, kollision mellan rubrik och mötesväljare, dubblerad hjälp samt svårfunna aktiva steg i ett långt flöde.
- Pekarhantering och tangentbordsval i den delade grafen. SVG:n följer nu panelbredden direkt vid snabb minskning, även före nästa omritning. Köp- och säljmarkörer följer med proportionellt.
- Två skilda kontrollfall för ett tomt arkiv och en bruten koppling mellan möte och beslut. Första testet lämnade beslut kvar efter att deras möten tagits bort.
- Bokföring och grafslut har fått egna datum och en förklaring. Indexväljaren använder grafens egen slutpunkt.

## Reproduktion och kvarvarande prov

Följ `Till-Claude-2-3.md`. Öppna `test.html` i förgrunden på localhost. Slutkörningen använde `test.html?bounded` för att kunna gå vidare om webbläsaren stryper bildrutorna. Då väntar varje bildrutesteg högst 42 ms innan layouten läses. Kontrollera slutraden och kör `performance.html` separat. Ett isolerat test av de tio datatillstånden finns på `test.html?bounded&faults`.

På fysisk iPhone återstår Safari, hemskärmsstart från HTTPS, liggande läge, säkra skärmkanter, stor text, VoiceOver, reducerad rörelse, tangentbord över sökfält, verkliga drag i grafer och 4G. Prova även med den kommande exporten, en misslyckad hämtning följd av lyckad omladdning och faktiska pilotdata när sådana finns. Ingen modell har aktiverats och ingen produktionsmiljö har ändrats.

