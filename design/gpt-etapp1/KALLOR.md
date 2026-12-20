# Underlag och licenser

## Projekt

Granskningen utgår från de båda texter som Theodor lämnade i uppdraget, SAMARBETSPROTOKOLL.md 1.1 och FRONTEND_HANDOVER.md daterade den 20 december 2026, samt tillgänglig tidigare projektkontext och Investment Lab 01. De två dokumenten kunde inte hämtas som filer på den granskade huvudgrenen. Den inklistrade lydelsen styrde arbetet.

- [Befintlig webbplats](https://theoulin-ai.github.io/ai-styrelsen/)
- [Publikt källträd](https://github.com/theoulin-ai/ai-styrelsen/tree/042ea6424c2443f77857e841316b65811a61ae4e)
- [Webbmall](https://github.com/theoulin-ai/ai-styrelsen/blob/042ea6424c2443f77857e841316b65811a61ae4e/site/template.html) och [dataexport](https://github.com/theoulin-ai/ai-styrelsen/blob/042ea6424c2443f77857e841316b65811a61ae4e/src/site.py)
- [Portföljhistorik](https://github.com/theoulin-ai/ai-styrelsen/blob/042ea6424c2443f77857e841316b65811a61ae4e/state/history.csv), [portfölj](https://github.com/theoulin-ai/ai-styrelsen/blob/042ea6424c2443f77857e841316b65811a61ae4e/state/portfolio.json) och [sida.json](https://github.com/theoulin-ai/ai-styrelsen/blob/042ea6424c2443f77857e841316b65811a61ae4e/state/sida.json)
- [Dagsrapporter](https://github.com/theoulin-ai/ai-styrelsen/tree/042ea6424c2443f77857e841316b65811a61ae4e/reports) för den 15, 18 och 19 december. Den senaste rapporten styr mötestexten.

Exempeldatans källa är git-version `042ea6424c2443f77857e841316b65811a61ae4e`. Filen `state/sida.json` var identisk med huvudgrenens hämtade version. SHA-256 är `d71ad667f3e95ba917e374591ce631ac3932512effdf11df3c1a02c8c36879a7`.

Kontrollerna avser återgivning och inbördes överensstämmelse mellan projektets filer. Ingen oberoende marknadsdataleverantör har granskat kurserna. Styrelsens texter och teser i exemplet är hämtade ur den publicerade rapporten. Inga nya råd eller egna modellbetyg har skrivits.

## Resurser

- [Natural Earth](https://www.naturalearthdata.com/about/terms-of-use/), [landpolygoner i skala 1:110m](https://github.com/nvkelso/natural-earth-vector/blob/master/geojson/ne_110m_land.geojson). Public domain. Förenklade landintervall är lagrade i earth.js. Kartan är en orienterande illustration.
- [Inter Variable Latin](https://cdn.jsdelivr.net/npm/@fontsource-variable/inter@5.2.5/files/inter-latin-wght-normal.woff2), The Inter Project Authors. SIL Open Font License 1.1. Full licenstext i `docs/next/assets/Inter-OFL.txt` samt inbäddad i den fristående filen.
- Symbol, gränssnittsikoner, portföljdiagram, fördelningsring och projektion är ritade i kod för denna prototyp. Typografiska förkortningar används i stället för externt laddade bolagslogotyper.
- Ingen tredjeparts-JavaScript laddas i klienten. Prettier användes lokalt som formateringsverktyg. Det krävs varken vid publicering eller körning.
