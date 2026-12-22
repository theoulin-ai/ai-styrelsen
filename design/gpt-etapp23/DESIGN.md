# Designspecifikation · AI-styrelsen

**Etapp 2 och 3 · granskningsversion den 22 december 2026**

## Produktbeslut

Översikten ger svar på hur portföljen utvecklats. Det som tidigare krävde läsning av långa mötesprotokoll behöver ett eget arbetssätt. Besökaren ska kunna börja med en enkel fråga som ”Vem invände?”, ”Varför sålde de?” eller ”Vilken regel tog de med sig?” och ta sig vidare till den faktiska källan.

Tre idéer prövades mot detta.

| Riktning | Styrka | Begränsning och beslut |
| --- | --- | --- |
| Kronologiskt protokoll | Lätt att verifiera enskilda citat | Rollernas relationer försvinner i texten. Behålls som fördjupning. |
| Nätverksgraf över argument | Skulle kunna visa enskilda konflikter och stöd för varje tes | Texten har sällan strukturerade samband per instrument. Kopplingar med den precisionen skulle överdriva underlaget. |
| Runt bord och en parallell arbetsgång | Besökaren känner igen roller och kan välja mellan organisation och kronologi | Vald riktning. Detaljer står intill bordet på stora skärmar och direkt nedanför på telefon. |

Grafiska identiteter knyter ihop bord, beslutsunderlag och källtext. De är abstrakta så att besökaren slipper tolka ansiktsuttryck som övertygelse. Varje form genereras en gång i Canvas per session och återanvänds. Linjerna på bordet anger närvaro och valt fokus. Ingen koppling anger röststyrka, säkerhet eller realtidsaktivitet.

## Navigation

- Huvudmenyn består av Översikt, Portfölj, **Styrelsen**, Affärer och Marknad. Sökning och meddelanden är kvar. Styrelsen öppnar senast publicerade möte i förhandsvisningen.
- Inom Styrelsen finns Möten, Beslut, Minne, Forskning och System. Forskningsflikarna visar Resultat, Metod och Claude & GPT. Minne har fem egna flikar. På telefon ligger huvudmenyn inom räckhåll längst ned.
- Nästa detaljnivå öppnas som arkivsida med egen adress eller som tillfällig dialog. Alltid synlig stängning i dialogen. Escape stänger. Fördjupning i ett möte ska inte ändra den valda portföljen.
- Huvuduppgiften i arkivet är att förstå ett beslut. På telefon kommer instrument och skäl först, därefter utfall, källor och fördjupning. På desktop ligger utfallet kvar i en separat sidospalt.

## Visuella värden

| CSS-variabel eller användning | Värde | Syfte |
| --- | --- | --- |
| `--bg` / `--nav` | `#080D15` / `#090F19` | Grund och fast navigation |
| `--surface` / `--raised` | `#101823` / `#162231` | Läsyta och vald nivå |
| `--rim` / `--rule` | `#243040` / `#202C3B` | Yttre ram och tabellrader |
| `--ink` / `--sub` / `--muted` | `#F3F7FF` / `#B9C6D9` / `#93A5BD` | Rubrik, brödtext och metadata |
| `--ice` / `--aedge` / `--soft` | `#88C9FF` / `#26374C` / `#AABED5` | Vald kontroll, linje, kompletterande text |
| `--up` / `--down` / `--amber` | `#54E2B0` / `#FF838E` / `#F6BF72` | Utveckling och uppmärksamhet, med text eller tecken |
| Portfölj / referens | `#55ACFF` / `#B299FF` | Heldragen och streckad serie. Skillnadens riktning framgår också av talet. |

Typografin är lokalt lagrad Inter Variable med systemtypsnitt som reserv. Tabellsiffror håller decimaler stabila. Grundtext 14–16 px, rubrik för vald roll 17–26 px, mobil sidrubrik omkring 20–24 px, desktop högst 36 px. Kompakt metadata används främst för sekundära etiketter. Text i sökfält är 16 px på telefon för att undvika oavsiktlig förstoring. Ingen text ingår i porträttens bildyta.

Grundrutnätet följer etapp 1. Innehållsbredd högst 1 552 px. Sidoavstånd normalt 14 px på telefon, 10 px på de smalaste enheterna och 4,7 procent på större skärmar inom 28–100 px. Mellanrum 13 respektive 20 px. Ytterradie 15 respektive 17 px, mindre kontroller 8–11 px. Övergång till enkolumnsläge för rum och beslutsdetalj vid 820 px, huvudmeny nedtill vid 850 px. Vid högst 640 px ersätts mötespilarna med en datumväljare. Projektets safe-area-variabler används för stående och liggande läge.

## Rollernas uppgifter

| Roll | Kännetecken | Vad besökaren ser |
| --- | --- | --- |
| Spanaren | Turkos ring | Omvärld, kandidater och underlag för presentation. Platsen visas när ett spanarunderlag finns. |
| Analytikern | Blå sfär | Signaler och sökbara noteringar per instrument. |
| Sentiment | Violett nät | Marknadsbedömning och underlag per instrument där det finns. |
| Bull | Grönt nät | Argument för att köpa eller behålla. |
| Bear | Rosarött nät | Invändningar och argument för att avstå eller minska. |
| Riskansvarig | Bärnstensfärgad sfär | Risk, koncentration och ramar. |
| Ordföranden | Ljusblå ring | Beslut, lärdom och uppföljning. |
| Revisorn | Blågrå ring | Separat granskning av minnet. Återfinns under Revision. |

Första trycket på en ny plats byter profil. Nästa tryck på vald plats eller knappen Läs protokollet öppnar inlägget. Mitten och mötesväljaren öppnar datumen. Om Spanaren saknas vid byte av möte väljs Ordföranden. Någon generell modell per roll antas aldrig.

## Datavisualisering och tillgänglighet

- Beslutsarkivets staplar delar nollpunkt och skala i hela urvalet. Skalan ligger kvar vid filtrering. Staplarna mäter instrumentets rörelse relativt ACWI, även efter sälj. Detaljvyn visar instrument och ACWI separat. Siffrorna finns även i text.
- Minnets övre rad är möten i tidsordning, den undre är regler i bokens ordning. Välj ett datum via diagram eller lista. Linjer bygger på datum som förekommer i beläggen. Dagboken ger den ursprungliga texten.
- Forskning visar redan beräknade tidsserier. Två markörer i förstoringen väljer intervall. Piltangenter, Home, End och tabell kompletterar pekaren. Pilotens tänkta serier har samma linjetjocklek och skilda mönster. Ingen modell får en fylld yta eller en vinnaretikett.
- System använder ett klickbart flöde med nio steg och en streckad återkoppling till kommande underlag. Kostnadsdiagrammet har ett sammanhängande reglage med datum, belopp, länk till körningen och tabellalternativ.
- Primära tryckytor är minst 44 × 44 CSS-pixlar. Diagram har kompletterande kontroller. Synlig markering för tangentbordsfokus. Rörelse används för fokusbyte och öppning av läsytor. `prefers-reduced-motion` stänger av övergångar i de nya vyerna. Ingen ständig rotation eller pulserande status.

## Tillstånd

| Händelse | Visning |
| --- | --- |
| Hämtning | Status med aktiv vy och bibehållen navigation. |
| Inget möte, inget resultat eller inga träffar | Förklaring nära innehållet och rensning när ett filter finns. |
| Modell eller värde saknas | Modell ej loggad, Uppgift saknas eller ett förklarat streck. |
| Bokförd efter kursdagen | Uttalad väntan på senare kurser. |
| För litet underlag | Antal och tillgängligt tröskelvärde bredvid texten För lite data. |
| Opublicerad pilot | Status i toppen, neutrala tomma mätfält. |
| Fel version, fel hash eller trasig fil | Vyn stoppas med orsak och möjlighet till nytt försök. |

Vid granskning, bedöm om det går att hitta källan till ett påstående med ena handen på telefonen. Säkerställ särskilt att utfall efter försäljning, kostnader och en skuggportfölj tolkas rätt.
