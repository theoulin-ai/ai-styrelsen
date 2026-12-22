# AI-styrelsen · Etapp 2 och 3

**Granskningsversion · 22 december 2026**  
Pappersportfölj – inga riktiga pengar – inte investeringsråd

Öppna **AI-styrelsen-2-3.html** i en webbläsare med JavaScript. Den innehåller typsnitt, all kod och hela det frysta underlaget. Fristående visning kräver ingen server. Filer på iPhone kan visa en förhandsvisning utan att köra skript. För ett riktigt test i Safari och som hemskärmsapp behöver Claude lägga den isolerade kopian på HTTPS.

## Prova det här först

1. Börja i **Möte 15**. Tryck på Riskansvarig. Du ser uppdraget, modellen och en del av inlägget. Tryck igen eller välj Läs protokollet för hela texten. Växla till Arbetsgång.
2. Öppna **Bull och Bear**. Läs invändningarna mot köpförslagen och gå vidare till riskbedömningen. Jämför med ordförandens sammanfattning.
3. Öppna **Sälj CBSH** från mötet. Se när affären bokfördes och varför utfallet saknas. Öppna det tidigare köpbeslutet om samma bolag. Där finns ett jämförbart utfall. Pröva även sökningen i Beslut.
4. Välj **Minne**. Välj mötesdatum 19 december i kartan. Öppna beläggen och följ länken till dagboken. Under Revision finns revisorns rapport och ändringar i boken.
5. Under **Forskning** kan du växla mellan portföljens rapportserie och alternativet efter AI-kostnad. Förstora grafen, ändra intervallet och öppna observationerna. I Metod förklaras vad som mäts. Claude & GPT visar pilotens upplägg och datastatus.
6. Följ **System → Regelspärrar** och kontrollera ramarna. Noderna länkar till den kodversion som granskades. Sådana källänkar kräver internet.

## Två visuella godkännanden

| Etapp | Det Theodor behöver kunna bedöma |
| --- | --- |
| 2 | Går det att se vilka som deltog, förstå uppgifterna och följa ett förslag fram till beslut, eventuell affär och tillgängligt facit? |
| 3 | Går det att skilja källtext från belägg, signal från underlag, metod från resultat och föreslagen pilot från publicerade mätvärden? |

En gemensam klient gör det möjligt att gå mellan vyerna utan att tappa sammanhanget. Varje etapp godkänns separat. Förhandsvisningen startar i Styrelserummet. Översikt, Portfölj, Affärer, Marknad och instrumenten finns kvar.

## I paketet

| Fil | Innehåll |
| --- | --- |
| `docs/next/` | Komplett statisk webbklient. Läser normalt `../data/`. För prov med frysta data, använd kommandot i meddelandet till Claude. |
| `example-data/` | 48 verifierade JSON-filer och ett provmanifest. Får aldrig skrivas över produktionsdata. |
| `AI-styrelsen-2-3.html` | Bärbar visning av samma kod och data. |
| `Till-Claude-2-3.md` | Integrationsordning och avgränsningar. |
| `DESIGN.md` | Visuella beslut, tillstånd och interaktionsprinciper. |
| `TEKNIK.md` och `DATAKONTRAKT.md` | Kodförändringar, data, antaganden, produktionsbehov och begränsningar. |
| `TESTER.md` och `tests/` | Testresultat, provkörning, källkontroll och saker som återstår på fysisk enhet. |
| `skarmbilder/` | Faktiska webbläsarbilder. |
| `SHA256SUMS.txt` | Kontrollsummor för leveransen. |

Kursdata avser 18 december. Senaste mötet hölls 19 december. Exporten omfattar bokföring den 21 december. Underlaget är en ögonblicksbild hämtad från [den publika källversionen](https://github.com/theoulin-ai/ai-styrelsen/tree/838768ae2cb42cdae7e6ee8b7fade066eccef888). Inget i paketet publicerar sidan, aktiverar GPT eller ändrar portföljen.
