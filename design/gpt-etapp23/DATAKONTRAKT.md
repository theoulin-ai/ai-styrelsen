# Data till Claude · befintligt och föreslaget

**Utgåva för granskning · 2026-12-22**

Detta är en läsbeskrivning av det medföljande provet. Claude äger schemat och den löpande exporten. Provets nya delar är ett kontraktsförslag. De 28 befintliga datafilerna är byteidentiska med källan. Därutöver finns fem nya register och 15 protokoll. Manifestet innehåller kontrollsummor för alla 48.

## Spårbarhet

| Uppgift | Källa |
| --- | --- |
| Granskat publikt träd | [838768ae2cb42cdae7e6ee8b7fade066eccef888](https://github.com/theoulin-ai/ai-styrelsen/tree/838768ae2cb42cdae7e6ee8b7fade066eccef888) |
| Källmanifest | [docs/data/manifest.json](https://github.com/theoulin-ai/ai-styrelsen/blob/838768ae2cb42cdae7e6ee8b7fade066eccef888/docs/data/manifest.json), schema `1.0.0`, rapport-id `2026-12-18-1032c94ce7d5dcbb` |
| Genererad | 21 december 2026 kl. 23.08.18 svensk tid. Fältet `källa` i manifestet avser exportens egen källreferens. `source_commit` avser den frysta kopian av hela trädet. |
| Kursdag, möte, revision, bokföring | 18, 19, 20 respektive 21 december 2026. Dessa fyra händelser är olika. |
| Portfölj och instrument | `docs/data/overview.json`, `docs/data/trades.json` och 26 instrumentfiler |
| Mötesord och beslut | `state/meetings.json`, `state/sida.json`, `logs/DATUM.json` och `reports/DATUM.md` |
| Lärdomar, granskning, kostnader | `state/portfolio.json`, `state/sida.json` och den publika revisorsloggens modellfält |
| Metod | `src/webdata.py`, `src/learning.py`, `src/board.py`, `src/main.py`, portfölj- och orderkoden, `config.yaml`, överlämningen och protokoll 1.1 |
| Pilotdata | Ingen publicerad pilotexport i den granskade versionen. Frånvaro av export säger inget säkert om drift utanför materialet. |

Kör `python3 tests/fixture.py SÖKVÄG_TILL_UPPACKAD_KÄLLVERSION NY_KATALOG` för att reproducera urvalet. Skriptet är låst till detta underlag och stoppar vid avvikande version, tvetydiga affärer eller ändrat förväntat antal. Det skriver bara till en tom, fristående katalog. Ingen beräkning av avkastning eller risk ingår.

## Gemensamma regler för filerna

Varje objekt har `schema_version`, `snapshot_id` och `data_date`. ISO-datum utan klockslag är kalenderdagar. `null` betyder okänt. Noll är ett mätvärde. För andelar är 1 lika med 100 procent. Fältnamn med `_pp` är redan i procentenheter. Alla filer är UTF-8. Listor i tidsordning går från äldst till nyast om inte annat anges.

Provmanifestet behåller källans rapport-id för originalfilerna, lägger till `fixture: true` och `source_commit` samt kontrollsummor för de nya filerna. Vid riktig export ska hela mängden versioneras tillsammans och få ett gemensamt unikt rapport-id. Skriv manifestet sist. Backend ska dokumentera sin version i `docs/data/SCHEMA.md`.

### Etapp 2

| Fil | Struktur som används |
| --- | --- |
| `board.json` | `meetings[]` i tidsordning med `date`, `number`, `market_date`, `cost` i USD, `type`, `has_scout`, `models` per roll och `decisions[]` med id. Även `revision_date` och `stage`. |
| `meetings/YYYY-MM-DD.json` | `meeting` enligt registret, `notes[]` av formen [ticker, signal, text], `counts`, `sentiment.marknad`, `sentiment.instrument`, `bull`, `bear`, `risk`, `chair.{summary,lesson,next,policy,policy_motivering}`, `scout`, `rejected[]` och `theses[ticker].{before,at_meeting}`. `stances` är reserverat för kommande källstöd. |
| `decisions.json` | `items[]` med `id`, `number`, `date`, `ticker`, `name`, `action` i buy/sell/hold, `reason`, `target_weight`, `status`, valfritt `trade_id` och `outcome`. `reliability` är källans varning. |
| `trades.json` | Befintlig struktur. `trade_id` kopplar bokföring och affärsdetalj till ett beslut. Kontroll av sida, instrument och datum mot tillgängligt facit. |

**Rollnycklar** är `spanare`, `analyst`, `sentiment`, `bull`, `bear`, `risk` och `chair`. Provets äldre möten har sex fasta roller. Det senaste mötet har även Spanaren. Modellen hämtas ur anropsloggen för det enskilda mötet. När modelluppgifter saknas används ingen nutida standardmodell som historisk ersättning.

**Kopplingar i provet**. Ett tillfälligt besluts-id bildas av mötesdagen och en ordningssiffra. Ett avslut kräver exakt träff på ticker, sida, fullständigt motiv samt bokföringsdag och tid från den strukturerade raden och statusen. Ett utfall kräver samma ticker, handelsdag, sida och de 220 tecken som sparats i facit. Två avvakta-beslut har ingen affär. 22 beslutsrader har varsin affär. Av dessa har 21 ett direkt återgivet utfall. Försäljningen av CBSH den 21 december har inget utfall.

**Tolkning**. `outcome.kurs_sedan_sek` och `outcome.acwi_sedan_sek` är andelar. `outcome.mot_acwi` är en relativ skillnad uttryckt som bråk och formateras till procentenheter. `börsdagar_sedan` anger horisonten. Efter en försäljning är det fortfarande det sålda instrumentets rörelse som jämförs med ACWI. Olika affärer har olika lång uppföljning. Ingen träffkvot eller värdering av ledamöternas förmåga har räknats fram.

## Etapp 3

### Institutionellt minne och system

- `memory.json` innehåller `lessons[]` med `date` och `text`, `book[]` med `regel, typ, belägg, sedan`, `history[]` med `date, antal, ändring, av`, `archive[]` med även `struken, av`, `audits[]`, `themes[]`, `qa[]` och `reviewer`. Källans fältnamn i varje objekt bevaras.
- Kartan söker bokstavliga ISO-datum i `belägg` som motsvarar ett faktiskt möte. Varje träff anger ett omnämnande. Ett datum i ett intervall får bara en koppling om det är utskrivet. Högst 20 senaste möten visas i bilden medan alla datum är sökbara i listan. Ingen säker kedja av ändringar för en regel finns i underlaget.
- `system.json` innehåller `tier` inklusive `steps[]`, `rules`, `policy`, `policies[]`, `vakt`, `costs[]` med `date, usd, typ, steg` samt `universe` och `candidates`. Diagrammet visar de senaste 18 tillgängliga kostnadsraderna. Alla rader nås i listan. Kostnadssteg beskriver konfiguration. Roller i ett historiskt protokoll följer i stället faktiska anrop.

### Forskningsserier

`overview.performance.unit` måste vara `fraction_since_start`. Varje punkt har `d`, `run` och `v` med `nav`, `ACWI` och `nav_after_ai`. Den första punkten är den rapporterade startpunkten, inklusive rapporterad kostnad i alternativserien. Behåll de två observationerna den 1 december. Rapporten innehåller 15 punkter på 14 kursdagar. Grafen använder lika avstånd per rapportpunkt.

`metrics.excess_acwi_pp` och `metrics.after_ai_cost_ret` hämtas direkt. Skillnaden i procentenheter är beräknad före avrundning i källan. `volatility` och `sharpe` har 13 observationer mot minsta antal 60. `drawdown` följer källans separat angivna tröskel. `value, n, min_n, tillräckligt, method` används per mått. Värden med otillräckligt underlag undertrycks. `kpi.ret` och `kpi.shadow` ersätter inga forskningsmått.

### Föreslaget kontrakt för den blinda piloten

Provet har `status = unavailable` och alla resultatfält är `null`. Följande tabell är ett gränssnitt för framtida export. Ingen pilot aktiveras av webbappen.

| Fält i `experiment.json` | Betydelse |
| --- | --- |
| `status` | `unavailable`, `collecting`, `ready` eller `paused`. Vid unavailable förblir alla mätvärden dolda. |
| `period` | Gemensamma `start` och `end` i ISO-format. Samma insättningar och jämförbar period ska säkerställas av backend. |
| `manager.claude` och `manager.gpt` | Samma fält `ret` som andel i SEK, `bss` som Brier Skill Score och `cost_usd`. `manager.acwi_ret` anger referensen under samma period. |
| `forecasts` | `n_raw`, `n_effective` och `tillräckligt`, baserat på ett gemensamt jämförbart urval. Brier visas bara med flagga och positivt effektivt antal som inte överstiger råantalet. |
| `reviewer` | `n`, `tillräckligt` och `hit_rate` för reservationer med facit. Egen gräns oberoende av förvaltarbetyget. |
| `disagreements` | `n` och `net_sek` efter API-kostnad. Värdet levereras färdigberäknat. |
| `reservations[]` | `ticker`, `date`, `risk` och `outcome` i text eller null tills facit finns. |
| `series` | `unit = fraction_since_start` och `points[]` med `d, claude, gpt`. Strikt stigande datum, rätt gemensamma ändpunkter och minst två samtidiga observationer krävs. Null bryter kurvan. |

Poängsättning, referens vid prognostillfället, veckourval, 20 börsdagars horisont och effektivt antal hör till backend. Presentationen följer separata frågor för förvaltare och granskare. Texterna är fasta mallar. Varken vinnare, orsakssamband eller statistisk överlägsenhet genereras. Den riktiga resultatvyn måste valideras på faktiska publicerade serier när piloten har sådana.

## Vad Claude behöver leverera för nästa fördjupning

| Behov | Begärda fält och innebörd | Syns i provet idag |
| --- | --- | --- |
| Separata datum i översikten | Leverera `meta.booked_at` som ett eget ISO-datum vid efterbokföring, skilt från `meta.data_date` och `performance.points[].d`. | Dagens förhandsvisning läser datumet i `meta.updated` endast vid känt bokföringsformat. Vid okänd text utelämnas den extra raden. |
| Permanent beslutskedja | `meeting_id, decision_id, thesis_id, fill_ids[], as_of, outcome_id, lesson_ids[]`. Stabila id:n även vid flera möten per dag och delavslut. | Exakta kopplingar i det frysta urvalet. Endast ett protokoll per dag. |
| Ståndpunkt per instrument | `{meeting_id, role, ticker, stance, rationale, risk, source_ref}` med uttryckligt läge för uteblivet svar. | Tickerbundna analyser samt textträffar från fria inlägg. Ingen automatisk rösttolkning. |
| Full lärdomshistorik | `{lesson_id, version, previous_id, changed_at, author_role, event, evidence_ids[], reason}`. Inkludera sammanslagning och strykning. | Bok, dagbok, arkiv, datumomnämnanden och ändringssammanfattningar. |
| Jämförbara prognoser | Daterade prognoser, `model_version, reference_at_issue, horizon, outcome, matured_at, included, exclusion_reason` och gemensamt underlag. | Metod, datastatus och villkorad visning av färdiga sammanfattningar. |
| Versionsriktig systembild | `role_catalog, node_id, links[], effective_from, model_version, rule_set_id, execution_rules, last_attempt, last_success, failure_reason`. Vitlista endast publika fält. | Fast kodkarta, faktiska roller och senast publicerade uppgifter. |

Framtida export bör fortsätta exkludera privata loggar och känsliga uppgifter. Vid ofullständigt underlag levereras tomma listor eller null och en begriplig anledning.
