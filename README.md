# Majoitusvieraiden viestiavustaja

Projekti on vielä mitä suurimmassa määrin kesken. Nykyinen versio palvelee yhtä kuvitteellista yritystä. Suunnitelma sen laajentamisesta monen yrityksen RAG-alustaksi on tiedostossa [`docs/superpowers/specs/2026-12-09-rag-alusta-design.md`](docs/superpowers/specs/2026-12-09-rag-alusta-design.md). Suunnitelmaa ei ole vielä toteutettu.

Avustaja käsittelee majoitusyrityksen vieraiden viestit. Jokaisesta viestistä se:

1. **luokittelee** viestin (sisäänkirjautuminen, pysäköinti, valitus, varauksen muutos, kiireellinen, muu)
2. **hakee** vastauksen yrityksen omasta tietopohjasta upotusvektorihaulla (RAG)
3. **laatii vastausluonnoksen**, jonka ihminen hyväksyy tai muokkaa ennen lähetystä
4. **siirtää ihmiselle** kiireelliset ja epävarmat tapaukset kirjoittamatta niihin itse vastausta.

Yritys on kuvitteellinen ("Koivurannan mökit"), mutta rakenne on suunniteltu niin, että sen voisi viedä tuotantoon.

## Arkkitehtuuri

```
vieraan viesti ──► POST /api/messages ──► (taustatehtävä) Pipeline
                                              │
          ┌───────────────────────────────────┼─────────────────────────────┐
          ▼                                   ▼                             ▼
  sääntöpohjainen hälytys          Claude: luokittelu           bge-m3-upotushaku
  (vesivuoto, 112, locked out…)    (structured output)          tietopohjasta (top-4)
          └──────────────┬────────────────────┘                             │
                         ▼                                                  │
              kiireellinen? ──kyllä──► IHMISELLE (ei luonnosta, ohjeet näkyviin)
                         │ ei                                               │
              haun paras osuma < kynnys? ──kyllä──► IHMISELLE               │
                         │ ei                                               │
                         ▼                                                  ▼
              Claude: luonnos VAIN lähteistä ◄──────────────────────────────┘
              (answerable, used_source_ids, missing_info)
                         │
       answerable=false / epävarma luokka ──► IHMISELLE
                         │
                         ▼
               ODOTTAA TARKISTUSTA ──► ihminen: hyväksy / muokkaa / hylkää ──► lähetys
```

| Tiedosto | Sisältö |
|---|---|
| `avustaja/config.py` | Asetukset (mallit, kynnysarvot, hakemistot), jotka voi ylikirjoittaa ympäristömuuttujilla |
| `avustaja/kb.py` | Lukee tietopohjan markdown-tiedostot. Jokainen `##`-otsikko on oma hakukappaleensa, ja sillä on vakaa tunniste. |
| `avustaja/retrieval.py` | Paikallinen upotusmalli (sentence-transformers), indeksin välimuisti ja kosinihaku |
| `avustaja/llm.py` | Claude API: luokittelu ja luonnos Pydantic-skeemoilla (`messages.parse`) |
| `avustaja/pipeline.py` | Päätöslogiikka: milloin luonnos tehdään ja milloin viesti siirretään ihmiselle |
| `avustaja/db.py` | SQLite: viestit, tilat ja audit-loki (kuka hyväksyi, muokattiinko luonnosta) |
| `avustaja/sender.py` | `Sender`-rajapinta. Demossa hyväksytyt vastaukset kirjoitetaan tiedostoon `data/outbox.jsonl`. |
| `avustaja/main.py` | FastAPI: vastaanotto, tarkistusjono, hyväksyntä ja tilastot |
| `avustaja/static/index.html` | Tarkistajan käyttöliittymä |
| `tietopohja/*.md` | Talon säännöt, ohjeet ja usein kysytyt kysymykset |
| `eval/` | 80 testikysymystä (`kysymykset.jsonl`) ja arviointiskripti (`run_eval.py`) |
| `tests/` | Yksikkö- ja API-testit. Kielimalli ja haku korvataan testeissä valekomponenteilla. |
| `docs/superpowers/specs/` | Suunnitelma projektin laajentamisesta |
| `projektiohjeet.md` | Yleiset työtapa- ja laatuohjeet omille projekteille |

Tietokanta, upotusindeksin välimuisti ja outbox tallentuvat kansioon `data/`, joka ei ole versionhallinnassa.

### Asetukset

Kaikki asetukset luetaan tiedostosta `avustaja/config.py`, ja ne voi ylikirjoittaa ympäristömuuttujilla:

| Muuttuja | Oletus | Merkitys |
|---|---|---|
| `AVUSTAJA_LLM_MODEL` | `claude-opus-5-5` | Luokittelun ja luonnosten kielimalli |
| `AVUSTAJA_CLASSIFY_EFFORT` / `AVUSTAJA_DRAFT_EFFORT` | `low` / `medium` | Mallin effort-taso luokittelussa ja luonnoksessa |
| `AVUSTAJA_EMBED_MODEL` | `BAAI/bge-m3` | Upotusmalli |
| `AVUSTAJA_TOP_K` | `4` | Haettavien kappaleiden määrä |
| `AVUSTAJA_MIN_RETRIEVAL_SCORE` | `0.45` | Hakupisteiden kynnys, jonka alittava viesti siirtyy ihmiselle |
| `AVUSTAJA_MIN_CONFIDENCE` | `0.6` | Luokittelun varmuus, jonka alittava viesti siirtyy ihmiselle |
| `AVUSTAJA_KB_DIR` / `AVUSTAJA_DATA_DIR` | `tietopohja/` / `data/` | Tietopohjan ja datan hakemistot |

## Käynnistys

```bash
python -m venv .venv && source .venv/bin/activate
pip install torch --index-url https://download.pytorch.org/whl/cpu   # CPU-versio, kevyempi
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
uvicorn avustaja.main:app --reload
```

Avaa http://localhost:8000. Ensimmäisellä käynnistyksellä ladataan bge-m3-malli (noin 2 Gt).

Testit eivät tarvitse API-avainta eivätkä upotusmallia:

```bash
python -m pytest
```

## Arviointi

```bash
python -m eval.run_eval --retrieval-only     # ilmainen: hakutarkkuus + kynnysarvon kalibrointi
python -m eval.run_eval --full --limit 10    # pikatesti oikealla mallilla (maksullinen)
python -m eval.run_eval --full               # kaikki 80 kysymystä
```

Täysi ajo mittaa luokittelun tarkkuuden luokittain, kiireellisten viestien tunnistusasteen (recall), väärät hälytykset sekä sen, menikö viesti oikein ihmiselle tai luonnosvaiheeseen. Jokaisen ajon tulokset tallentuvat kansioon `eval/tulokset/`.

### Upotusmallien vertailu (80 kysymystä, 73 joilla oikea lähde tietopohjassa)

| Malli | hit@1 | hit@4 | MRR |
|---|---|---|---|
| multilingual-e5-small | 64,4 % | 84,9 % | 0,736 |
| multilingual-e5-base | 74,0 % | 90,4 % | 0,823 |
| multilingual-e5-large | 87,7 % | 95,9 % | 0,922 |
| **BAAI/bge-m3** (valittu) | **89,0 %** | **98,6 %** | **0,931** |

**Havainto:** hakupisteillä ei pysty luotettavasti erottamaan kysymyksiä, joihin tietopohjasta löytyy vastaus, niistä, joihin ei löydy. Jakaumat menevät päällekkäin välillä 0,38–0,60. Siksi kynnys (0,45) on vain karkea suodatin, ja varsinaisen tarkistuksen tekee luonnosmallin `answerable`-kenttä. Kynnys on mallikohtainen, joten se pitää kalibroida uudelleen, jos upotusmallia vaihdetaan.

## Tuotantoa varten tehdyt ratkaisut

- **Mitään ei lähetetä ilman ihmistä.** Lähetys tapahtuu ainoastaan `approve`-kutsussa. Tilasiirtymä on atominen, joten kaksi tarkistajaa ei voi lähettää samaa viestiä kahdesti.
- **Kaksi kerrosta kiireellisten tunnistukseen.** Kielimallin lisäksi käytössä on sääntöpohjainen hälytyssanalista. Turha hälytys maksaa vähän, mutta ohitettu vesivuoto paljon. Hälytyssanat toimivat silloinkin, kun API ei ole käytettävissä.
- **Häiriöt eivät pysäytä jonoa.** API-virhe, mallin kieltäytyminen tai puuttuva avain siirtää viestin ihmiselle. Viesti ei koskaan jää käsittelytilaan.
- **Prompt injection.** Vieraan viesti on mallin syötteessä tagien sisällä, ja mallia ohjeistetaan kohtelemaan sitä datana. Luonnosmalli näkee vain haetut ohjekappaleet, ei esimerkiksi ovikoodeja.
- **Lähdeviitteet tarkistetaan.** Jos malli viittaa lähteeseen, jota sille ei annettu, viite poistetaan. Jos luonnoksessa ei ole lainkaan lähdeviitettä, viesti siirtyy ihmiselle.
- **Malli ei saa luvata rahaa.** Kehotteessa on kielletty lupaamasta hyvityksiä, alennuksia ja varausmuutosten vahvistuksia.
- **Audit-loki ja laatumittari.** `/api/stats` kertoo, kuinka suuri osa luonnoksista hyväksyttiin sellaisenaan. Se on hyvä tuotantomittari luonnosten laadulle.

## Jatkokehitys

- [ ] Täysi arviointiajo oikealla mallilla ja tulosten kirjaaminen tähän
- [ ] Hybridihaku (BM25 + vektorit) ja uudelleenjärjestys (reranker) vaikeille osumille, kuten "kaasun haju"
- [ ] Integraatio oikeaan kanavaan (sähköposti, Airbnb tai Booking.com) `Sender`-rajapinnan taakse
- [ ] Tarkistajan muokkausten keruu: muokatut vastaukset kertovat suoraan, mitä tietopohjasta puuttuu
- [ ] **ML-laajennus:** käyttöasteen tai hinnan ennustemalli (scikit-learn / LightGBM), jonka piirteinä ovat viikonpäivä, kausi, pyhät ja tapahtumat
