# CLAUDE.md – projektikohtaiset ohjeet

Tämä tiedosto kertoo, mikä tämä projekti on, mitä on päätetty ja miten työ etenee.
Yleiset työtapa- ja laatuohjeet ovat tiedostossa `projektiohjeet.md`, jota ei muokata.
Jos nämä ohjeet ja `projektiohjeet.md` ovat ristiriidassa, tämä tiedosto voittaa.
Projektin sisällöstä päättää hyväksytty suunnitelma
`docs/superpowers/specs/2026-12-09-rag-alusta-design.md`.

Lue ennen työn aloittamista:
1. tämä tiedosto
2. `projektiohjeet.md`
3. suunnitelma (`docs/superpowers/specs/`)
4. `DECISIONS.md`, kun se on olemassa (vaihe 1)

## 1. Mikä projekti on

Monen yrityksen RAG-alusta majoitusvieraiden viesteille. Projekti on portfolionäyte
trainee-hakuihin, ei tuote. Sen pitää osoittaa kaksi asiaa:

1. RAG-haun laatu mitataan, ja hakua parannetaan mittausten perusteella.
2. Tietoturva, testaus ja yritysten tietojen erottelu on hoidettu kunnolla.

Tärkein laatukriteeri: omistajan pitää pystyä perustelemaan haastattelussa jokainen
osa. Siksi isot päätökset tekee omistaja, ja ne kirjataan DECISIONS.md:hen.

## 2. Nykytila (päivitetty 2026-12-17)

| Asia | Tila |
|---|---|
| Suunnitelma | Hyväksytty 2026-12-09 (Lylled/automaticanswer#1), laajennus 2026-12-11 (Lylled/automaticanswer#2). Molemmat mainissa. |
| Toteutussuunnitelma vaiheelle 1 | `docs/superpowers/plans/2026-12-16-vaihe-1-runko.md`, hyväksytty (PR #4). Muut vaiheet saavat oman suunnitelmansa, kun edellinen on valmis. |
| Vaihe 1 (runko) | Käynnissä. Tehtävät 1–5 valmiit (uv-projekti, `config.py`, Makefile, DECISIONS.md, Docker Compose ja testitietokanta, migraatioajuri, skeema ja RLS, FastAPI ja `/health`). RLS tarkistettu aliagentilla 2026-12-17 ja löydökset korjattu (omistajarooli `guest_rag_owner`, migraatio 003 vähimmille oikeuksille). Jo ajettuja migraatioita ei muuteta, vaan tehdään uusi. Seuraavaksi tehtävä 6 (CI, Dependabot, README). |
| Koodi repossa | Uusi runko `src/guest_rag/`. Vanha versio on commitissa `359335e` (tagi `legacy-v0` luotava GitHubiin, ks. vaiheen 1 tehtävä 1). |
| DECISIONS.md, lukitiedosto, lint, mypy, .env.example | Valmiit. CI puuttuu (vaiheen 1 tehtävä 6). |
| Testit | 44 testiä, kaikki menevät läpi (`make db-up && make check`). Pilviympäristössä Docker-daemon käynnistetään ensin komennolla `dockerd`. |

Omistaja halusi aloittaa hallitusti alusta, koska vanha koodi oli lähes kokonaan
Clauden tekemää. Uusi koodi rakennetaan pienin askelin niin, että omistaja ymmärtää
jokaisen osan.

## 3. Vanha koodi: mitä se tekee ja miksi

Vanha versio palvelee yhtä kuvitteellista yritystä (Koivurannan mökit). Sitä kannattaa
lukea, koska suunnitelma ottaa siitä mukaan ideoita ja yksittäisiä paloja.

### Putki

```
POST /api/messages → tallennus tilaan "processing" → taustatehtävä:
  1. haku: bge-m3-upotus, kosinihaku, 4 parasta kappaletta
  2. hälytyssanat (regex) + Claude-luokittelu
  3. kiireellinen?                → needs_human, ei luonnosta (haetut ohjeet näytetään)
  4. paras hakupiste < 0.45?      → needs_human, ei luonnosta
  5. Claude-luonnos vain lähteistä (answerable, used_source_ids, missing_info)
  6. answerable=false, ei viitteitä tai luokittelun varmuus < 0.6 → needs_human
  7. muuten                       → pending_review
Ihminen: approve (→ sent, lähetys outboxiin) tai reject (→ rejected)
```

### Moduulit

| Tiedosto | Rooli | Huomioita |
|---|---|---|
| `avustaja/config.py` | Asetukset dataclassina, ympäristömuuttujat `AVUSTAJA_*` | Oletusmalli on Opus; suunnitelmassa Haiku 5.5 |
| `avustaja/kb.py` | Markdown → kappaleet. Jokainen `##`-otsikko on oma kappaleensa, tunniste `tiedosto#otsikko-slug`. | Päällekkäiset tunnisteet ovat virhe |
| `avustaja/retrieval.py` | `Retriever`-protokolla, `Embedder` (sentence-transformers, lazy import), numpy-kosinihaku, indeksin välimuisti hashilla | Protokolla mahdollistaa valekomponentit testeissä |
| `avustaja/llm.py` | Claude `messages.parse` + Pydantic-skeemat `Classification` ja `Draft`. Kaikki API-virheet muutetaan `LLMUnavailable`-poikkeukseksi. | Vieraan viesti `<vieraan_viesti>`-tageissa; keksityt lähdeviitteet poistetaan |
| `avustaja/pipeline.py` | Päätöslogiikka ja hälytyssanat (`URGENT_PATTERNS`) | Ei lähetä mitään itse |
| `avustaja/db.py` | SQLite: `messages` ja `audit_log`. `mark_reviewed` on atominen tilasiirtymä (`UPDATE … WHERE status IN …`). | |
| `avustaja/sender.py` | `Sender`-protokolla, demossa `data/outbox.jsonl` | |
| `avustaja/main.py` | FastAPI-tehdas `create_app()`, riippuvuudet injektoitavissa | Moduulitason `app = create_app()` luo `data/`-kansion jo importissa |
| `avustaja/static/index.html` | Tarkistajan käyttöliittymä, ei build-vaihetta | Käyttäjän syöte escapetaan `esc()`-funktiolla |
| `eval/run_eval.py`, `eval/kysymykset.jsonl` | 80 testikysymystä; hakumittarit (hit@1, hit@4, MRR), kynnyksen kalibrointi, täysi ajo Claudella | Tulokset `eval/tulokset/` (gitignore) |
| `tests/` | `FakeLLM` ja `FakeRetriever` (`conftest.py`). Ei API-kutsuja eikä upotusmallia. | |

### Vanhan koodin ratkaisut ja perustelut

- **Mitään ei lähetetä ilman ihmistä.** Lähetys tapahtuu vain `approve`-kutsussa.
  Atominen tilasiirtymä estää saman viestin lähettämisen kahdesti. Jos lähetys
  epäonnistuu, viesti palautetaan jonoon.
- **Kaksi kerrosta kiireellisten tunnistukseen.** Hälytyssanat toimivat, vaikka API ei
  vastaisi. Turha hälytys maksaa vähän, ohitettu vesivuoto paljon.
- **Häiriö ei jätä viestiä jumiin.** Mikä tahansa virhe siirtää viestin ihmiselle.
- **Hakupisteiden kynnys on vain karkea suodatin.** Mittaus näytti, että vastattavien ja
  vastaamattomien kysymysten pistejakaumat menevät päällekkäin (0,38–0,60). Varsinainen
  tarkistus on luonnosmallin `answerable`-kenttä. Kynnys on mallikohtainen.
- **Upotusmalli bge-m3** valittiin mittaamalla neljä mallia (hit@1 89,0 %, hit@4 98,6 %,
  MRR 0,931). Tulokset ovat README:ssä.

### Mitä uuteen otetaan ja mitä poistetaan (suunnitelman mukaan)

- **Otetaan:** hälytyssanat, lähdeviitteiden tarkistus, arvioinnin pohja, `LLMUnavailable`-malli
  virheille, atominen tilasiirtymä, protokollat ja valekomponentit testeissä.
- **Poistetaan:** luokitteluvaihe (kiireellisyyden tunnistavat hälytyssanat ja luonnosmallin
  kenttä), vanha tietopohja (`tietopohja/`), SQLite ja numpy-haku.
- `projektiohjeet.md` säilyy.

## 4. Tehdyt päätökset

Omistajan tekemät päätökset (suunnitelmasta). Näitä ei muuteta kysymättä.

| Päätös | Valinta |
|---|---|
| Aineisto | Rakenteinen data YAML:ssä + kielimalli kirjoittaa tekstit kerran; deterministinen validointi |
| Yritykset | 3 tyyppiä (mökit, kaupunkiasunnot, hiihtokeskus), 15–25 kohdetta kukin, kohteen sääntö voittaa yrityksen säännön |
| Tietokanta ja haku | PostgreSQL + pgvector, suomenkielinen tekstihaku, RLS yritysten erotteluun |
| Kieli ja kehys | Python + FastAPI |
| Upotus ja uudelleenjärjestys | Paikalliset bge-m3 ja bge-reranker-v2-m3 |
| Kielimalli | Haiku 5.5 oletuksena, Sonnet 5.5 vertailuna |
| Vektori-indeksi | HNSW käytössä näytteenä skaalautuvuudesta. Vertailussa raakavoimahaku, HNSW ja IVFFlat (IVFFlat oppimisen takia): viive, recall, hit@5, rajauksen vaikutus. Johtopäätös README:hen. |
| Skaalautuvuustesti | Keinotekoinen data (oikeista vektoreista johdettu, kiinteä siemenluku), esim. 10 000 – 1 000 000 riviä. Näyttää, millä datamäärällä indeksi alkaa kannattaa. Ei CI:ssä. |
| Kieli | Koodi ja README englanniksi, aineisto ja demo suomeksi |
| Esittely | README + animaatio + livedemo omalta koneelta (Docker Compose), ei julkista demoa |
| Ablaatio | 3 chunkkausta × 2 hakua × 2 uudelleenjärjestystä = 12 yhdistelmää, kohderajaus aina päällä |
| Viive | Vaiheittain p50/p95/p99, laitteisto kirjataan, lämmittelyajot. **TTFT jätetään pois.** |
| Vastaaminen | Kolme tasoa: automaattinen (tiukat deterministiset ehdot), luonnos + ihminen, vain ihminen. Automaattinen oletuksena pois päältä, varjotila ennen käyttöönottoa. Raha-asiat, varausmuutokset ja valitukset eivät ole koskaan automaattisia. |

Toteuttaja päättää itse ja kertoo yhdellä rivillä: taulut ja migraatiotyökalu,
palastelun koko, RRF-parametrit, kirjautumisen yksityiskohdat, käyttöliittymän
toteutustapa, testikysymysten määrä (tavoite useita satoja) ja lukitustyökalu
(ehdotus uv). Kirjautumismekanismi kirjataan DECISIONS.md:hen.

## 5. Vaiheet

1. Runko: projektirakenne, CI, DECISIONS.md, Docker Compose ja Postgres (RLS skeemassa alusta asti)
2. Aineisto: YAML-skeema, generointi ja validointi
3. Haku ja lähtötason mittaus
4. Ablaatioruudukko ja raportti (`docs/reports/`, englanniksi)
5. Luonnokset, kolmen tason päätös, faktatarkistus ja varjotila
6. Ajanotto, viiveanalyysi, optimointi, indeksivertailu ja skaalautuvuustesti
7. Kirjautuminen ja kattavat erottelutestit
8. Käyttöliittymä, demo ja README

Jokaiselle vaiheelle tehdään oma toteutussuunnitelma skillillä superpowers:writing-plans
(`docs/superpowers/plans/`) ennen toteutusta.

## 6. Toimintatapa tässä projektissa

- **Omistajan käyttöraja on rajallinen.** Etene pienin, valmiiksi testatuin askelin.
  Yksi askel = pieni muutos → testit → commit. Älä aloita seuraavaa vaihetta kysymättä.
- **Isot päätökset tekee omistaja.** Esitä 2–3 vaihtoehtoa hyvine ja huonoine puolineen
  ja odota. Pienet päätökset tee itse ja kerro yhdellä rivillä (`projektiohjeet.md`, kohta 2).
- **Toteutustapa:** lähtökohtaisesti Native (superpowers:executing-plans) eli toteutus tässä
  istunnossa. Aliagentteja käytetään tarvittaessa, esimerkiksi tietoturvan kannalta
  tärkeiden tehtävien (RLS) tarkistukseen.
- **Docker ennen tietokantatestejä:** muistuta omistajaa ottamaan Docker käyttöön ennen
  testejä, jotka tarvitsevat tietokantaa.
- **Selitä.** Omistajan pitää ymmärtää jokainen osa. Kerro epäilmeisestä koodista
  1–2 lauseella, mitä se tekee ja mitä kannattaa tarkistaa.
- **Ei API-kutsuja testeissä.** Kielimalli ja upotusmalli korvataan testiversioilla.
  Arviointi ja aineiston generointi ajetaan erikseen, eivätkä ne kuulu CI:hin.
  Kerro etukäteen, jos jokin ajo maksaa.
- **Kun suunnitelmaa laajennetaan,** muutos tehdään suunnitelmatiedostoon omassa
  PR:ssään, ja omistaja hyväksyy sen ennen toteutusta.
- **Git:** työ tehdään omissa brancheissa ja yhdistetään mainiin PR:llä.
  Commit-viestit Conventional Commits -etuliitteillä (`docs:`, `feat:`, `test:` jne.).
  Tähänastiset viestit ovat suomeksi.
- **Valmis tarkoittaa** `projektiohjeet.md`:n kohtaa 12: testit läpi paikallisesti ja
  CI:ssä, lint ja tyypit puhtaina, README vastaa koodia, päätökset kirjattu.

## 7. Skillit

| Tilanne | Skill |
|---|---|
| Suunnitelman pilkkominen vaiheiksi (seuraavaksi) | superpowers:writing-plans |
| Logiikka, parsinta, mittarit, validointi | superpowers:test-driven-development |
| Bugi tai epäonnistuva testi | superpowers:systematic-debugging |
| Ennen kuin sanot jonkin olevan valmis | superpowers:verification-before-completion |
| Iso muutos ydinlogiikkaan | egm-lite (omistaja käynnistää; voit ehdottaa) |
| Käyttöliittymä (vaihe 8) | frontend-design |

## 8. Komennot (vanha koodi)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m pytest                              # ei tarvitse API-avainta eikä upotusmallia
uvicorn avustaja.main:app --reload            # vaatii ANTHROPIC_API_KEY:n ja lataa bge-m3:n (~2 Gt)
python -m eval.run_eval --retrieval-only      # ilmainen hakumittaus
python -m eval.run_eval --full --limit 10     # maksullinen
```

Vaiheessa 1 nämä korvautuvat Docker Composella ja komennolla `make check`.
Päivitä tämä osio silloin.

## 9. Tämän tiedoston ylläpito

Päivitä osio 2 (nykytila), kun vaihe valmistuu tai suunnitelma muuttuu. Kun vanha koodi
on poistettu, lyhennä osio 3 muutamaan riviin siitä, mitä vanhasta otettiin mukaan.
