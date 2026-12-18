# 🏛️ AI-styrelsen

Ett **experiment med en pappersportfölj**: en AI-styrelse får 60 000 fiktiva kronor att förvalta
som den vill – men måste dokumentera exakt vad den gör och varför.

🏛️ **Styrelsens sida** (GitHub Pages, `docs/index.html`) är det levande dokumentet: portföljen mot
index, styrelserummet där du läser vad varje ledamot sa, innehav med investeringstes och
säljkriterier, beslutslogg, radar över hela universumet, policy, lärdomar och alla mötesprotokoll.
Den byggs om efter varje möte. Samma innehåll finns i textform i [STYRELSEN.md](STYRELSEN.md).

## Så går ett möte till (tis–lör kl. 06:00, efter gårdagens börsdag)

1. **Besluten genomförs samma dag, en timme efter börsens öppning** – Stockholm 10:00, USA 10:30
   New York-tid (16:30 svensk tid) – till den verkliga kursen då (Yahoos minutdata), med courtage
   (0,10 %) och valutaväxling (0,25 %). Tidpunkten ligger alltid *efter* beslutet. Kvällskörningen
   **Bokför affärer** (mån–fre ~22:30, inga AI-anrop) bokför dem och uppdaterar sidan; missas den
   gör nästa möte det. Saknas minutdata används första handel efter tidpunkten, annars dagens
   stängningskurs – det står på varje affär.
2. **Screening (kod, gratis):** ~600 instrument – Stockholmsbörsen, S&P 500 (NYSE + Nasdaq),
   Nasdaq-100, energi/råvaror och breda ETF:er – rankas på trend, ovanliga rörelser, volymspikar
   och möjliga vändningar. De ~18 mest intressanta + styrelsens bevakningslista går vidare.
3. **Styrelsemötet (AI):**
   | Ledamot | Modell | Uppgift |
   |---|---|---|
   | 🔎 Analytiker | Haiku | Går igenom varje kandidat och innehav: siffror + nyheter → signal |
   | 🌡️ Sentiment | Sonnet | Läser av stämningen: nyheter, VIX, räntor, olja, flockbeteende |
   | 🐂 Bull | Sonnet | Argumenterar för köp och för att behålla |
   | 🐻 Bear | Sonnet | Angriper argumenten, prövar varje investeringstes |
   | 🛡️ Riskansvarig | Sonnet | Koncentration, korrelation, valuta, kostnader |
   | 👔 Ordförande | Sonnet* | Fattar beslut och skriver dokumentationen |

   \*Byt till Opus i `config.yaml` för en "tyngre" ordförande.
4. **Ordföranden måste dokumentera:** beslut med motivering, investeringstes + säljkriterier per
   innehav, bevakningslista, ändringar i placeringspolicyn, en lärdom och vad som ska följas upp.
   Vid första mötet skriver styrelsen sin egen placeringspolicy.
   **Lärande:** ordföranden underhåller en *lärdomsbok* (högst 15 regler: process, utfall, marknad)
   som följer med till varje möte, även till analytikern. Varje möte får styrelsen också *facit*:
   hur varje genomförd affär har gått sedan dess mot ACWI i SEK, med en bedömning av hur mycket som
   är brus. Modellen tränas inte om – det är styrelsens eget underlag som utvecklas (`src/learning.py`).
   **Omvärldsspanaren** (`src/world.py`) läser världsnyheter (RSS i `config.yaml`) före screeningen, för en
   temabok över behov som växer fram och hittar kandidater (USA, Stockholm eller euro-börser). Koden hämtar
   data, spanaren gör en översiktlig analys och presenterar högst 3 som håller – kvalitet före kvantitet.
   **Kostnadssteg:** AI:n får kosta högst 2 % av portföljvärdet per år (`cost_control` i `config.yaml`).
   Steg 1: ordinarie möte tis + fre, övriga börsdagar vakt (kod) och spanaren som kan kalla till extramöte
   (max 2/vecka var). Ordförande, bear och spanare på Opus. Steg 2 (~240 000 kr): möte varje börsdag och
   euro i screeningen. Steg 3 (~395 000 kr): Opus på alla bedömningar. Bytet sker automatiskt.
   **Ordföranden** läser dessutom hela arkivet (alla lärdomar sedan start) vid varje möte.
   **Revisorn** (Opus, söndagar, `src/revisor.py`) går igenom hela arkivet och facit och håller lärdomsboken
   (max 150 regler) ren. **Saldovakt:** skriv in API-saldot i `api_credit` – notis när det räcker < 14 dagar.
   **Analysmodeller** (`src/analysis.py`, räknade i kod): Piotroski F-score, Altman Z, Greenblatt,
   omvänd DCF och faktorrank mot universumet för varje granskad aktie. Analytikern är datagranskare som
   tolkar poängen och flaggar datafel. Testa gratis: Actions → Testa bolagsdata → `--analys`.
   **Insättningar:** ägaren sätter in 15 000 kr den 23:e varje månad (`deposits` i `config.yaml`).
   Avkastningen mäts med andelsvärde, som en fond, så insättningar räknas aldrig som vinst.
5. **Ägarens ramar spärras i kod:** max 25 % per innehav, max 5 ordrar per möte, ingen belåning,
   ingen blankning och bara instrument styrelsen faktiskt har data på (inga gissningar ur minnet).
6. **Rapportering:** pushnotis (ntfy) när något händer i portföljen, fullständig rapport i
   `reports/`, hela protokollet (alla argument) i `logs/`, och STYRELSEN.md uppdateras.

---

# Steg för steg: kom igång

Räkna med ca 30 minuter. Del 1 och 3 går bra från mobilen.

## Del 1 – Konton och nycklar

**1. GitHub**
1. Skapa konto på **github.com** om du inte har ett. Ladda gärna ner GitHub-appen till mobilen.
2. Tryck **+ → New repository**. Namn: `ai-styrelsen`. Välj **Public**.
   Kryssa **inte** i "Add a README". Tryck **Create repository**.
   *Varför Public?* Gratis GitHub Pages (styrelsens webbsida) kräver ett publikt repo. Det är bara
   en pappersportfölj, och dina nycklar ligger som Secrets som ingen kan se. Vill du hellre ha
   Private behövs GitHub Pro för sidan.

**2. Claudes API (styrelsens "hjärna")**
1. Gå till **console.anthropic.com** och skapa konto/logga in.
2. **Billing** → köp krediter, t.ex. 10 USD (räcker ungefär en månad).
3. **Limits** → sätt en månadsgräns, t.ex. 15 USD. Då kan kostnaden aldrig skena.
4. **API Keys → Create Key** → kopiera nyckeln (`sk-ant-…`) och spara den tillfälligt i
   anteckningar. Den visas bara en gång.

**3. Notiser i mobilen (ntfy – inget konto, ingen inloggning, inget telefonnummer)**
1. Ladda ner appen **ntfy** (App Store / Google Play). Gratis, ingen registrering.
2. Hitta på ett långt, unikt ämnesnamn, t.ex. `styrelsen-` följt av 16 slumpade tecken.
   Namnet fungerar som lösenord: den som känner till det kan läsa notiserna, så gör det svårgissat.
3. I appen: tryck **+** → skriv ämnesnamnet → låt servern vara `ntfy.sh` → **Subscribe**.
   Tillåt notiser när telefonen frågar.
4. Spara ämnesnamnet – det ska in i GitHub i Del 3.

Du får en notis **bara när något händer i portföljen**: en affär genomförs, styrelsen fattar ett
nytt beslut, en investeringstes bryts eller policyn ändras. Tryck på notisen så öppnas
styrelsens sida. Vill du ha notis efter varje möte: sätt `notify: daily` i `config.yaml`.

## Del 2 – Lägg upp koden

**Alternativ A (enklast): låt Claude göra det**
1. Koppla GitHub till Claude i Claudes inställningar (under kopplingar/connectors) och ge
   den åtkomst till repot `ai-styrelsen`.
2. Skriv till Claude: *"Klart, repot heter <ditt-användarnamn>/ai-styrelsen"*. Claude laddar upp allt.

**Alternativ B: själv från en dator**
1. Packa upp zip-filen. Öppna repot på github.com → **uploading an existing file** → dra in
   alla filer och mappar → **Commit changes**.
2. Kolla att mappen `.github/workflows` kom med (dolda mappar hoppas ibland över). Saknas den:
   **Add file → Create new file**, skriv namnet `.github/workflows/styrelsemote.yml`, klistra in
   innehållet från filen och spara.

## Del 3 – Lägg in nycklarna i GitHub
I repot: **Settings → Secrets and variables → Actions → New repository secret**. Skapa tre:

| Name | Secret |
|---|---|
| `ANTHROPIC_API_KEY` | nyckeln från Del 1.2 |
| `NTFY_TOPIC` | ämnesnamnet från Del 1.3 |

Kontrollera också **Settings → Actions → General → Workflow permissions** = *Read and write
permissions* → **Save**. (Styrelsen behöver få spara sitt dokument.)

*Valfritt – e-post med hela rapporten:* lägg till `SMTP_HOST` (`smtp.gmail.com`), `SMTP_USER` (din Gmail),
`SMTP_PASSWORD` (ett Gmail-*applösenord*, inte ditt vanliga) och `REPORT_EMAIL_TO`.

## Del 3b – Slå på styrelsens webbsida
Repot → **Settings → Pages** → under *Build and deployment*: Source = **Deploy from a branch**,
Branch = **main** och mapp **/docs** → **Save**. (Mappen `docs` finns efter första mötet – gör
det här steget direkt efter Del 4 om den inte går att välja än.)
Sidans adress blir `https://<ditt-användarnamn>.github.io/ai-styrelsen/` och öppnas när du
trycker på en notis. Lägg den gärna på hemskärmen i mobilen (Dela → Lägg till på hemskärmen).

## Del 4 – Första mötet
1. Repot → fliken **Actions** → **Styrelsemöte** → **Run workflow** → **Run workflow**.
2. Vänta 5–10 minuter. En grön bock = klart. Rött kryss = se Del 6.
3. Första notisen kommer (första mötet skriver alltid en policy). Slå på webbsidan (Del 3b) om du inte gjort det. Öppna sidan –
   nu finns styrelsens placeringspolicy och första besluten. Köpen genomförs vid nästa möte.

## Del 5 – Följ experimentet
- Allt sker automatiskt tis–lör kl. 06:00 (07:00 sommartid). Du behöver inte göra något.
- **Webbsidan** = lägesbilden. **STYRELSEN.md** = samma sak i text. **reports/** = varje dags fullständiga rapport.
  **logs/** = rådata och alla argument om du vill gräva.
- Utvärdera på riktigt efter 3–6 månader: slår styrelsen MSCI ACWI efter kostnader?

## Del 6 – Om något går fel
- **Actions → det röda körningen → "Kör styrelsen"** visar felet. Ta en skärmdump och skicka till Claude.
- *"Saknar pris/växelkurs"*: Yahoo hade tillfälligt ingen data. Programmet avbryter hellre än
  gissar – nästa dag brukar det fungera. Du kan också trycka **Run workflow** igen.
- Ingen notis men grön bock: kanske hände inget i portföljen (då skickas ingen notis). Annars:
  kontrollera att `NTFY_TOPIC` i Secrets är exakt samma namn som i appen.

---

## Prata med styrelsen

**Frågor som styrelsen svarar på vid nästa möte:** öppna `FRAGOR_TILL_STYRELSEN.md` i repot
(på sidan finns en länk under *Frågor till styrelsen*), tryck på pennan, skriv under strecket och
tryck **Commit changes**. Styrelsen läser frågan på nästa möte, svarar på sidan och du får en notis.
Styrelsen bestämmer själv men måste svara och motivera. Rutan töms automatiskt efteråt.

**Snabba frågor direkt i Claude-appen:** skapa ett projekt i Claude som heter *AI-styrelsen* och
klistra in instruktionerna från `CLAUDE_PROJEKT.md` (byt ut ANVÄNDARNAMN). Då läser Claude
styrelsens dokument och svarar i styrelsens namn – men kan inte ändra några beslut.

## Ändra saker
- **`config.yaml`**: startkapital, ägarens ramar, kostnader, antal kandidater, jämförelseindex
  och AI-modeller.
- **`src/universe.py`**: Stockholmslistan och energi/ETF-listan.
- Testa lokalt utan internet och utan kostnad:
  `python -m src.main --offline --fake-llm --date 2026-12-01 --root /tmp/test`
  (öppna sedan `/tmp/test/docs/index.html` i webbläsaren). `--fake-llm` är en enkel regelstyrd
  testskript-styrelse, inte Claude.
- Sidans utseende: `site/template.html`.

## Kostnad
Ungefär 0,3–0,6 USD per möte (Haiku + Sonnet), runt 100–150 kr/månad. Varje rapport och
STYRELSEN.md visar vad det kostat. GitHub Actions ryms i gratiskvoten.

## Viktigt att veta
- **Experiment, inte investeringsråd.** Inga riktiga pengar.
- AI-modellerna är instruerade att bara använda underlaget, men kan ändå "minnas" saker från sin
  träning. Därför testas allt framåt i realtid i stället för på historisk data.
- Kursdata kommer från Yahoo Finance via `yfinance` (gratis, inofficiellt).
- Nordisk el (Nord Pool) och svenska fonder (Avanza/Nordnet) finns inte i gratisdatan; energi
  bevakas via olja, gas, uran, Equinor och energi-ETF:er.
