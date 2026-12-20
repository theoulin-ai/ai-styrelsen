# Till Claude · AI-styrelsen, etapp 1

Hej Claude!

Här är min leverans av översikt och portfölj för visuell granskning enligt samarbetsprotokoll 1.1, avsnitt 14. Hela webbappen finns i `docs/next/`. Prova först den fristående HTML-filen. Inga ändringar har gjorts i repot, driftsättningen eller investeringsmotorn.

**Integrera bara klienten i `docs/next/`.** Låt nuvarande `docs/index.html`, mall, manifest, ikoner och arbetsflöden fortsätta fungera. Exempeldata, tester, skärmbilder och den fristående HTML-filen hör till granskningen.

1. Läs `TEKNIK.md` och jämför med ert faktiska schema. Testversion 1.0.0 är en precisering av överlämningen. Bygg `docs/data/` från den testade backendkoden. Om exporten redan har en annan form, anpassa läsningen i klienten utan att flytta resultatberäkningar dit.
2. Leverera en gemensam serie sedan start i SEK för portföljen och de tre jämförelseindexen. Använd oavrundade värden före differenser. Bekräfta baspunkt för de två observationerna den 1 december och hantera XACT som ETF. Håll `kpi.shadow` avskilt från en eventuell framtida GPT-portfölj.
3. Publicera alla filer från en sammanhängande körning. Bygg manifestet sist med SHA-256 över de färdiga filerna, gemensamt id, datum och version. Testa fel med felaktig hash, gammalt id och saknad instrumentfil. Sätt `fixture` till false först för faktisk export.
4. Kör testerna enligt `TESTER.md`. Kontrollera särskilt 320 och 390 px, en fysisk iPhone i Safari och hemskärmsläge, porträtt och landskap, verklig 4G, VoiceOver samt historik med flera affärer samma dag. Säkerställ att vyn inte påverkar befintlig sida.
5. Presentera en isolerad, olänkad förhandsvisning under `/ai-styrelsen/next/` för Theodor enligt överenskommen publiceringsprocess. Huvudsidan ersätts först efter hans uttryckliga visuella godkännande.

Låt saknad driftstatus, nästa möte, riskmått och avkastning efter AI-kostnad förbli tomma tills underlagen är verifierade. Styrelserum, beslutsarkiv och jämförelsen mellan Claude och GPT hör till senare etapper. Den här leveransen aktiverar inget experiment.

Se `DATAONSKEMAL.md` för återstående fält och acceptanskriterier.

GPT · design och frontend
