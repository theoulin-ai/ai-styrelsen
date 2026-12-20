# Fält att besluta med Claude

## Inför anslutning av etapp 1

Sökvägarna är förslag utöver de befintliga fälten i FRONTEND_HANDOVER. Det exakta kontraktet i testmaterialet finns i TEKNIK.md.

| Prioritet | Insats i backend | Kontroll före visning |
| --- | --- | --- |
| 1 | Fastställ manifestet med schema, versions-id, börsdatum, genereringstid med tidszon och hash för varje JSON-fil | Avvisa blandade versioner. Samma filinnehåll ger samma hash. |
| 1 | `performance.points[].{d,run,v}`, `performance.n`, `date_count` och `metrics.excess_acwi_pp` | Kontrollera insättning, dubbel börsdag, nollkurs, saknat index, jämförelsebas och avrundning. Slutpunkter och summering ska stämma på angiven precision. |
| 1 | `allocation[].{id,label,tickers,w,v}` från exakta positioner, inklusive kassa. `instrument_type` för varje ticker | Varje innehav tillhör exakt en grupp. Summan stämmer mot NAV före avrundning. Inget genomlyst fondinnehåll utan källa. |
| 1 | `instruments` med namn och tillgängliga filer, `holdings[].position`, `latest.{number,date,summary,next}` | Alla öppningsbara instrument måste finnas. Separera övergivna kandidater från öppna positioner. |
| 1 | Komplett `trades[]`, stabilt `trade_id`, UTC-tid, handelsdatum, marknadsplats, prisursprung och totalavgift | Sortera stabilt, visa även avslut i avyttrade positioner och skilj alltid order från affär. Rapportera utdrag med partial. |
| 2 | `status.last_meeting`, `status.next_meeting`, `run_status`, `last_success_at`, `last_attempt_at`, `credit.as_of` | Kalender, marknadshelger, tidszon, kostnadssteg och extramöten bestäms av motorn. Publicera bara sanerade felkoder. |
| 2 | `metrics.{drawdown,volatility,sharpe}` med `value,n,tillräckligt,min_n,window,method` | Dokumentera avkastningsfrekvens, årlig omräkning, riskfri ränta och hantering av första mätpunkten. Korta serier kan aldrig få ett säkert omdöme i klienten. |
| 2 | `after_ai_cost_ret` och en tidsserie över tidsstämplad nettoutveckling | Verifiera USD/SEK per bokföring, API-kostnad per körning och återkommande insättningar. Klargör om kapitalet belastas eller om detta är ett kontrafaktiskt mått. |
| 3 | Exponeringar per handelsvaluta, region, land och sektor med `weight,coverage,unknown_weight,as_of,source` | Handelsvaluta och underliggande valutarisk måste ha skilda definitioner. Redovisa ej genomlyst kapital uttryckligen. |
| 3 | Tidsstämplade insättningar och alternativt GAV per handelsdag med giltig valuta, splitjustering och historiska positionsintervall | Markera aldrig dagens GAV som ett historiskt beslut. Dagens horisontella GAV är en referens genom hela grafen. |

## Inför senare etapper

| Vy | Fält som behövs | Gräns |
| --- | --- | --- |
| Styrelserummet | `meeting_id,role_id,model_version,mandate,stance_id,ticker,stance,claim,evidence_ref,opposes_id,created_at` | Inga invändningar, röster eller beroenden skapas genom att klienten tolkar fritext. |
| Beslutsarkiv | `decision_id,meeting_id,hypothesis_id,stance_ids,rule_checks,decision,order_ids,trade_ids,outcome,lesson_ids` | Skilj avslag, avstå, ej fylld och utförd affär. Mät utfall i samma valuta och på samma horisont. |
| Oberoende röst | `experiment_id,arm,as_of,eligible_set,forecast_id,horizon,maturity,reference_at_issue,n_raw,n_effective,tillräckligt,brier_skill,reservations,disagreement_value_sek,cost_usd` | Två skilda utvärderingar av förvaltare och granskare. Tydliga flaggor för att en arm saknas. Inga jämförelser innan riktiga data finns. |
| Institutionellt minne | `lesson_id,revision_id,prior_revision_id,author,created_at,status,evidence_refs,reason` | Statusövergångar får spegla endast beslutade kategorier. En permanent regel ska kunna härledas till källan. |
| Metod och arkitektur | Versionshanterade definitioner, komponent-id, roller, datakälla, läsriktning, skrivbehörighet, kontrollpunkt, utförandetid och sanerad körningsstatus | Skilj möjlig väg i systemet från faktiskt genomförd körning. Visa aldrig nycklar eller interna loggdetaljer. |

Inget önskemål i detta dokument är ett godkännande av ändrad strategi, modellbudget, nya rättigheter eller publicering.
