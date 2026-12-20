# AI-styrelsen · Designspecificering för etapp 1

**Översikt och portfölj · Version 2 av prototypen · 20 december 2026**

## Produktbeslut

Översikten besvarar tre frågor i läsordning. Vad är portföljen värd? Hur går det mot världsindex? Vad har styrelsen gjort? Den som ser en intressant rörelse kan gå från en börsdag till en affär och vidare till tesen för instrumentet.

Jag jämförde tre riktningar mot samma kriterier.

| Riktning | Tid till första jämförelsen | Mobil | Spårbarhet |
| --- | --- | --- | --- |
| Tät terminal med sidomeny | Många värden på samma nivå | Kräver extra lager för navigering | Bra i tabeller |
| Mötesrapport först | Motiveringar tar plats före kurvan | Bra för långläsning | Tydlig text, svårare att följa en börsdag |
| Kapital och tidsserie först, vald riktning | Värde och ACWI i samma blick | Grafen får hela bredden och egen touchyta | Datum, affär, instrument och motivering går att öppna i följd |

Den publicerade mallen bäddar in mötesarkivet före första interaktionen. Den visar en stor saldovarning över värdet, flera index, en regnbågsfärgad stapel för varje innehav och mycket text i följd. Den äldre prototypen Investment Lab 01 hade luftigare typografi men upprepade flera etiketter och hade bara två korta instrumentutdrag. Här samlas jämförelsen i ett diagram och en indexväljare. Saldoindikatorn hör till klockan, beloppen till driftsektionen och protokolltexten till ett eget läsläge.

## Form och betydelse

Symbolen består av tre stigande snitt som bildar ett A. Mörka, lågmälda ytor avgränsar analysen från sidhuvudet. Den ortografiska vyn över Nordatlanten består av ritade punkter ur Natural Earth. Två ortnamn på större skärmar öppnar innehav handlade i USD respektive SEK. Bågen är en geografisk illustration. Den kodar varken faktisk kapitalöverföring, uppkoppling eller direktkurser. På små skärmar beskärs bilden och ortnamnen tas bort.

| Variabel | Färg | Användning |
| --- | --- | --- |
| `--bg`, `--nav` | `#080d15`, `#090f19` | Bakgrund och navigation |
| `--surface`, `--raised` | `#101823`, `#162231` | Läsytor och kontroller |
| `--rim`, `--rule` | `#243040`, `#202c3b` | Kontur och radlinjer |
| `--ink`, `--sub`, `--muted` | `#f3f7ff`, `#b9c6d9`, `#93a5bd` | Huvudvärde, brödtext och metadata |
| `--blue` | `#69b5ff` | Val, länkar och fokus |
| Diagram | `#55acff`, `#b299ff` | Portfölj som heldragen linje, index som streckad linje |
| `--up`, `--down`, `--amber` | `#54e2b0`, `#ff838e`, `#f6bf72` | Tecken på utfall, varning och GAV |
| Fördelning | `#559fff`, `#44d8bf`, `#a890fb`, `#f5bd70` | Globala ETF:er, aktier, kassa, svensk ETF |

Inter Variable latin laddas lokalt i WOFF2. Operativsystemets typsnitt tar över om det behövs. Portföljvärdet har proportionell sättning och vikt 590. Rader, skalor och avläsningar använder tabellsiffror. Svenska decimaler och fasta mellanrum håller tal och enheter samman. Innehavens runda tecken är typografiska igenkänningsmärken. Koder och namn finns alltid i text.

## Skärmytor

| Bredd | Prioritet |
| --- | --- |
| 320–370 px | Två tal per rad till höger om ticker. Kursväljare under grafen. Ingen separat pil längst till höger. |
| 371–650 px | 14 px yttermarginal, 16 px inre marginal. Graf före innehav, sedan fördelning, senaste beslut och drift. |
| 651–850 px | En spalt med fler tabellkolumner. Fördelning och andelar sida vid sida. |
| Från 851 px | Toppnavigering och två spalter. Tabellen får tillbaka kolumner stegvis. Prioritera vikt, marknadsvärde och avkastning. |
| Stora skärmar | Upp till 1 552 px innehåll, 20 px mellanrum och 25 px invändigt. |

Primära rubriker 21–30 px, sektionsrubriker 16–18 px, brödtext 14–15 px, tabeller 12–14 px. Kontroller får minst 44 × 44 CSS-pixlar. Radens tryckyta omfattar även tomrummet. Datumetiketter på diagram är information. Öppna den förstorade vyn för värden i tabell. Topp och botten tar hänsyn till skärmens säkra yta. Ingen zoomspärr i viewport.

## Interaktion

- **Kurvor** har raka segment och tydliga avbrott vid null. Händelser samlas när markörerna ligger tätt. K och S avser bokförda affärer. En väntande order får aldrig en kursmarkör.
- **Dag för dag** kopplar samman kurvpunkter och affärer med börsdatum. Föregående och nästa flyttar ett steg. Vid två punkter på samma datum framgår vilken körning som skapade respektive punkt.
- **Förstoring** ger två handtag och flyttbart intervall. Tabellknappen visar de valda observationerna. På tangentbord flyttar pilarna markören, Home och End går till ändpunkterna och Escape avbryter.
- **Sök** öppnas med förstoringsglaset, snedstreck eller Ctrl/⌘ K. Matchning fungerar med eller utan diakritiska tecken. Innehavslistan kan sorteras och filtreras oberoende av den globala sökningen.
- **Fördelningen** har samma ordning i ringen och i listan. Välj en rad för att granska bakomliggande innehav. På mobil visar den förstorade dialogen även gruppbelopp. Ingen sektorexponering gissas för ETF:er.
- **Ögat** döljer portföljbelopp och antal i sifferfält under sessionen. Det är en visuell funktion. Priser, fritext och själva JSON-filerna är fortfarande läsbara.
- **Rörelse** används vid vybyte, när en dialog öppnas eller när en fördelningsgrupp pekas ut. Längderna ligger runt 160–220 ms. Ingen kontinuerlig marknadspuls. Reducerad rörelse stänger av övergångar och animationer.

## Tillstånd och bedömningsgränser

| Situation | Gränssnitt |
| --- | --- |
| Hämtning | Statusrad med namngiven resurs. Appens skal och varning finns kvar. |
| Tom lista | En text beskriver vad som är tomt. Filter och sökning går att ändra. |
| Värde saknas | Streck eller ”Uppgift saknas”. Ett verkligt nollvärde visas som noll. |
| För kort historik | Antal kända historikdatum och ”För lite data”. Om måttets eget n saknas visas n = —. |
| Nätfel eller fel version | Meddelande och nytt försök. Inga tysta byten till exempelsiffror. |
| Lågt API-saldo | Bärnstensfärgad indikator, daterad varning och källans egen uppskattning. |

## Fortsättning efter Theodors respektive godkännande

**Etapp 2.** Utgå från datumvyn och låt ett beslut öppna ett styrelserum. Visa varje roll som ett eget spår med mandat, ordagrant underlag och källreferens. Rita kopplingar först när en riktig identitet knyter förslag, invändning, beslut, avslut och utfall till varandra. Visa även avslag och beslut att avstå.

**Etapp 3.** Jämförelsen får symmetriska tabeller och likvärdig linjevikt. Visa Claude-styrelsen och den ensamma GPT-agenten med samma period, kostnadsdefinition och bas. Utvärdera granskaren separat från förvaltaren. Visa rått och effektivt n, mognadsdatum och fryst referensprognos. Publicera inga omdömen utan den gemensamma rapportmallen. Övriga vyer följer en regel över tid respektive en körning genom systemet. Dessa vyer ingår inte i denna etapp.
