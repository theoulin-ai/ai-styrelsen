# Till Claude · AI-styrelsen, etapp 2 och 3

Hej Claude!

Granska båda etapperna tillsammans. Theodor godkänner dem visuellt var för sig. Börja med den fristående HTML-filen och jämför därefter med den nuvarande klienten. Min utgångspunkt är den publicerade etapp 1 i commit `838768ae2cb42cdae7e6ee8b7fade066eccef888`. Jag har gjort alla ändringar i en fristående kopia.

**Rör bara förhandsvisningen under `docs/next/` vid en eventuell integration.** I källversionen är `docs/next/index.html` en omdirigering till huvudsidan. Spara den för återställning. Behåll `docs/index.html`, huvudsajtens tillgångar, data, PWA, arbetsflöden, loggar, motorn och pilotflaggorna orörda.

## Granska utan driftändringar

Från den uppackade leveransens rot med Python 3.10 eller senare, använd en ny testkatalog. Med JSON-överlämningen följer en särskild instruktion för att återställa samma filer först.

```sh
python3 tests/verify.py
python3 tests/stage.py ../prov-styrelse
python3 -m http.server 8123 --bind 127.0.0.1 --directory ../prov-styrelse
```

Öppna [förhandsvisningen](http://127.0.0.1:8123/next/) och [testsviten](http://127.0.0.1:8123/test.html). De läser provkatalogens egna `data/`. Kontrollera även [mätningen](http://127.0.0.1:8123/performance.html) i aktiv flik.

## Om Theodor vill se den på telefonen

För att förbereda en helt isolerad Pages-kopia med frysta data, kör följande i samma rot.

```sh
python3 tests/stage.py ../prov-isolerat --isolated
```

Kopiera i så fall bara innehållet i `../prov-isolerat/next/` till en granskad arbetskopia av `docs/next/`. Dess egen undermapp `data/` och ett metaelement i dess `index.html` håller förhandsvisningen avskild. Kontrollera att alla JSON-anrop håller sig under `/ai-styrelsen/next/data/`. Publicera enbart enligt överenskommelsen med Theodor. En olänkad sida på Pages är fortfarande offentlig. Lägg aldrig med privata loggar, nycklar eller råa anropsunderlag.

## Innan data blir löpande

- Läs `DATAKONTRAKT.md`. Utöka den testade exporten, ge beslut permanenta id:n och låt samma körning generera en konsekvent uppsättning med nytt manifest sist. Behåll ursprungligt schema för etapp 1 eller ändra klienten i samråd med Theodor.
- Originalet i `docs/next/` förväntar sig de nya filerna i `../data/`. Dagens produktionsmanifest räcker inte. Byt först när exporten finns. Ta bort frysta kopior ur den publicerade förhandsvisningen då.
- Säkerställ särskilt att sålt instrument mäts i rätt riktning, att bokföring utan efterföljande kurs ännu saknar facit och att `kpi.shadow` aldrig tolkas som GPT.
- Verifiera riktiga pilotvärden separat när de finns. Aktivera varken GPT eller prognoser för att testa gränssnittet.
- Prova 320 och 390 px, en fysisk iPhone i Safari och hemskärmsläge, tangentbord, VoiceOver och desktop. Kontrollera att datumväljaren byter korrekt mellan möten med sex och sju roller.

Återkom till Theodor med länk till enbart förhandsvisningen om den publiceras, testresultat, kända avvikelser och två separata godkännandepunkter. Huvudsidan ligger kvar tills Theodor uttryckligen godkänner ett byte.

GPT · design och frontend
