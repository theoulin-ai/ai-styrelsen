# Teknisk överlämning

**AI-styrelsen · etapp 2 och 3 · 2026-12-22**

## Vad som är byggt

Klienten är en lokal vidareutveckling av [den publicerade etapp 1](https://github.com/theoulin-ai/ai-styrelsen/tree/838768ae2cb42cdae7e6ee8b7fade066eccef888/docs). Källversionen har redan en uppdelad webbklient, data som hämtas från samma domän, en specifikation för andelsvärden och utökade riskmått. Den tidiga beskrivningen av en enda mall med hela rapporten inbäddad gäller föregångaren. Att återgå till den skulle förlora både den nuvarande navigationen och uppdelningen av data.

Granskningen utgick från protokoll 1.1 och överlämningen som Theodor gav i uppdraget, den publika källkoden och exporterade filer, den befintliga frontendens etapp 1, dagsrapporter, historik, mötesloggar och revisorns underlag. Användargränssnittet är en statisk läsare. Det gör inga anrop till modellleverantörer och har ingen väg för orderläggning, ändring av portföljen eller API-budgeten.

### Förändringar gentemot källversionen

| Fil i `docs/next/` | Ändring |
| --- | --- |
| `index.html` | Lokal laddningsordning för stil, rollgrafik och vyer. |
| `manifest.webmanifest` | Egen identitet med `id` och `scope` i undermappen. Start i styrelserummet. |
| `app.js` | Huvudmeny med Styrelsen, nya rutter, översikts- och affärslänkar, katalogval för JSON, återgång till arkiv och fokus i modal. |
| `ui.js` | Gemensamma symboler för styrelse och historik. |
| `chart.js` | Forskningsläge utan portföljvyns extra kontroller. Båda modellernas serier har samma linjevikt. Markörer placeras relativt grafen vid ändrad skärmbredd. |
| `atlas.js` | Ny modul med möten, beslutsarkiv, minne, forskning, jämförelse och system. Innesluten i en funktion. Använder klientens läsfunktion, delade formatterare, dialog och kurvritare. |
| `portraits.js` | Ny modul för lokalt genererade rollsymboler. Geometrin använder rollens ordningsnummer. Inga externa bilder. |
| `style.css` | Tydligare datum vid senare bokföring. SVG följer panelens bredd direkt vid rotation. |
| `atlas.css` | Nya vyer samt responsiva justeringar för menyn. |
| `earth.js`, `assets/` | Byteidentiska med källversionen. Inter och OFL-licensen ingår. Kartan i översikten bygger på Natural Earth. |

## Rutter och beteende

| Adress efter `index.html` | Resultat |
| --- | --- |
| Tomt fragment | Senast publicerat möte i förhandsvisningen |
| `#/`, `#/portfolj`, `#/i/VT`, `#/affarer`, `#/marknad` | Etapp 1 |
| `#/styrelsen` | Bordet och mötesväljaren |
| `#/styrelsen/2026-12-19/risk` | Möte och roll |
| `#/styrelsen/2026-12-19/analyst/flode` | Samma möte i arbetsordning |
| `#/beslut` | Sökning och filter |
| `#/beslut/2026-12-19-1`, `#/beslut/T0022` | Samma fall via beslut respektive affär |
| `#/minne`, `#/minne/dagbok/2026-12-19`, `#/minne/revision`, `#/minne/teman`, `#/minne/arkiv` | Lärdomsbok, dagbok, revision, teman och arkiv |
| `#/forskning`, `#/metod`, `#/jamforelse` | Resultat, metod och pilot |
| `#/system/rules` | Informationsflöde med regelkontrollen vald |

Rollbyte och val av systemnod uppdaterar fragmentet utan en ny historikpost för varje tryck. Relaterade beslut och mötesbyten använder separata adresser. Val av sökord och filter lever i den öppna fliken. Appen skriver ingen personlig historik. De öppna kodlänkarna går till den granskade versionen när ett giltigt `source_commit` finns. Annars går de till `main`.

## Laddning och skydd mot blandade versioner

1. Hämta `manifest.json` utan att förlita sig på en gammal cachepost. Kontrollera schema, rapport-id, datum och filkatalog.
2. Hämta `overview.json`. Vid öppning av styrelserummet tillkommer `board.json` och `decisions.json` parallellt samt filen för vald mötesdag. Marknads- och instrumentvyer behöver inga protokoll.
3. För JSON efter manifestet används filens SHA-256 som versionsparameter. På HTTPS eller localhost kontrolleras bytes mot manifestet före parsning. Samma `schema_version`, `snapshot_id` och `data_date` krävs. Detta upptäcker blandade filer. Servern med manifestet måste vara betrodd.
4. Filhämtningar delas inom en rapport via en minnescache. Ett misslyckat försök tas ur cachen. Svar från en tidigare rutt får inte ersätta vyn efter ett sidbyte. Klienten stoppar ett enskilt anrop efter 12 sekunder.
5. Text ur protokoll behandlas som data och HTML-escapas. Enkel rubrik- och fetstilsformatering appliceras efter escapning. Inga externa beroenden krävs för rendering. Källhänvisningar öppnas på användarens initiativ.
6. Ritade dimensioner, antal poster, urval, textträffar och omvandlingen av bråk till procent är presentationslogik. Nya finansiella mått och statistiska omdömen ska alltid levereras av testad backend.

## Tre sätt att läsa leveransen

| Variant | Datakälla | Användning |
| --- | --- | --- |
| Portabel HTML | `window.PREVIEW` med inbäddade JSON-objekt | Lokal granskning utan webbanrop. Kontrollsummorna verifieras när filen skapas. |
| Modulariserad klient | `../data/` | Lokal provkörning eller framtida versionshanterad export. |
| Isolerad provkopia | `./data/` | Genereras med `tests/stage.py --isolated`. Bara denna katalog och standardkatalogen tillåts. |

I den portabla filen finns samtliga möten för att fungera utan nät. Den har ingen PWA-installation. Den modulära klienten har egen manifestidentitet, lokala ikoner och stöd för hemskärmsläge. Den registrerar ingen service worker och lovar ingen frånkopplad drift. Det förenklar återställning och minskar risken för gamla underlag.

## Återställning och avgränsning

I den fixerade versionen innehåller `docs/next/` en omdirigering till huvudsidan. Återställ förhandsvisningen genom att återföra dess sparade filer och bara ta bort tillägg från denna leverans i samma undermapp. Blanda aldrig in `docs/gammal/` eller ersätt roten. Kontrollera även att framtida Actions-byggen bevarar förhandsvisningen.

Den frysta exporten ska bära `fixture: true` under hela sin livslängd. Blanda inte dess protokoll med nya kursdata även om kursdatum råkar vara samma. Höj sekundärversion för bakåtkompatibla tillägg och huvudversion vid kontraktsbrott. Denna läsare stödjer huvudversion 1.

## Kända avgränsningar

- Beslut och bokföring följer denna specifika datautgåva. Tillfälliga besluts-id:n ska ersättas innan permanent arkivering. Ett beslut med många delavslut kräver en lista med affärs-id:n och motsvarande nya vy.
- Återgivna mötestexter är AI-genererade och kan innehålla fel. Granskningen gäller återgivning och datakoppling. Den bekräftar inte modellernas marknadspåståenden.
- Systemkartan är en förenklad bild av kodvägar. Färg anger valt steg. Kostnadsloggen beskriver passerade körningar och planerade mötestider återges så som de såg ut vid exporten.
- Avvikande portföljvärden i en senare bokföring kan inte användas som slutpunkt för den tidigare rapportserien. Forskningsgrafen och dess fyra mått följer rapportserien. I provet är bokföringen från 21 december och rapportserien slutar den 18 december. Översikten visar båda datumen. Indexväljaren anger respektive series sista grafvärde.
- Riktiga pilotutfall saknas. Protokoll 1.1 är ett utkast. Ingen kontroll i klienten aktiverar, godkänner eller utvärderar pilotdrift.
- Äldre iOS, VoiceOver, förstorad systemtext, fysisk pekskärm, installation och verklig 4G återstår att verifiera. Se testprotokollet.
