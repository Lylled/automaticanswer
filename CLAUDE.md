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

## 2. Nykytila (päivitetty 2026-12-26)

| Asia | Tila |
|---|---|
| Suunnitelma | Hyväksytty 2026-12-09 (Lylled/automaticanswer#1), laajennus 2026-12-11 (Lylled/automaticanswer#2). Molemmat mainissa. |
| Vaihe 1 (runko) | Valmis ja yhdistetty mainiin 2026-12-17 (Lylled/automaticanswer#5, suunnitelma `docs/superpowers/plans/2026-12-16-vaihe-1-runko.md`). RLS tarkistettu aliagentilla 2026-12-17 ja löydökset korjattu. |
| Vaihe 2 (aineisto) | Haarassa `claude/adoring-volta-j1oh6m`, suunnitelma `docs/superpowers/plans/2026-12-23-vaihe-2-aineisto.md`. Koodi, 3 yritystä, 60 kohdetta ja 63 tekstiä (Sonnet 5.5) ovat valmiit. |
| Seuraavaksi | Omistaja lukee otoksen teksteistä (3 yritystekstiä ja 9 kohdetta). Sen jälkeen PR mainiin ja vaiheen 3 (haku ja lähtötason mittaus) toteutussuunnitelma. |
| Koodi repossa | `src/guest_rag/` (config, api, db/migrate, db/tenant, corpus/models, corpus/loader, corpus/rules, corpus/properties, corpus/facts, corpus/writer, corpus/texts), `corpus/` (aineisto YAML:nä ja tekstit), `migrations/` 001–003, `tests/`. |
| Testit ja CI | 246 testiä, `make db-up && make check`. GitHub Actions ajaa samat tarkistukset tietokannan kanssa. Pilviympäristössä Docker-daemon käynnistetään ensin komennolla `dockerd`. |
| Avoimet asiat | Tagi `legacy-v0` (commit `359335e`) puuttuu GitHubista, koska pilviympäristö ei salli tagien pushia. Mainin suojaussääntö vaatii PR:n, mutta ei vielä läpäistyä CI:tä: pakollisten tarkistusten lista on tyhjä. |

Omistaja halusi aloittaa hallitusti alusta, koska vanha koodi oli lähes kokonaan
Clauden tekemää. Uusi koodi rakennetaan pienin askelin niin, että omistaja ymmärtää
jokaisen osan.

## 3. Vanha koodi

Vanha yhden yrityksen versio (`avustaja/`, Koivurannan mökit) poistettiin vaiheessa 1. Se
löytyy commitista `359335e` (tagi `legacy-v0`). Suunnitelman mukaan siitä otetaan myöhemmissä
vaiheissa uudelleen kirjoitettuina:

- hälytyssanat kiireellisille viesteille (vesivuoto, 112, lukkiutuminen): toimivat, vaikka API ei vastaa
- lähdeviitteiden tarkistus (keksityt viitteet poistetaan) ja vieraan viesti omissa tageissaan
- `LLMUnavailable`: kaikki API-virheet yhdeksi poikkeukseksi, ja virhe siirtää viestin ihmiselle
- atominen tilasiirtymä (`UPDATE … WHERE status IN …`), jottei samaa viestiä lähetetä kahdesti
- protokollat ja valekomponentit (`FakeLLM`, `FakeRetriever`) testeissä
- arvioinnin pohja (hit@k, MRR, kynnyksen kalibrointi). Havainto: hakupisteiden jakaumat menevät
  päällekkäin, joten kynnys on vain karkea suodatin ja varsinainen tarkistus on luonnosmallin
  `answerable`-kenttä.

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

## 8. Komennot

```bash
cp .env.example .env          # kerran
uv sync
make db-up                    # PostgreSQL + pgvector: kehitys 5432, testit 5433
make migrate                  # migraatiot ja app_user-salasana .env:stä
make run                      # API osoitteessa http://localhost:8000
make check                    # ruff, mypy, pytest + kattavuus (vaatii make db-up)
make corpus-properties        # arpoo kohteet uudelleen (siemenluku kiinteä, ilmainen)
make corpus-texts ARGS="--model claude-haiku-5-5 --dry-run"   # tekstit; ilman --dry-run MAKSAA
make db-down
```

## 9. Tämän tiedoston ylläpito

Päivitä osio 2 (nykytila), kun vaihe valmistuu tai suunnitelma muuttuu. Kun vanha koodi
on poistettu, lyhennä osio 3 muutamaan riviin siitä, mitä vanhasta otettiin mukaan.
