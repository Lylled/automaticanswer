# Suunnitelma: monen yrityksen RAG-alusta majoitusvieraiden viesteille

Tila: hyväksytty 2026-12-09, laajennus (ablaatio, viive, automaattinen vastaaminen) hyväksytty 2026-12-11,
vektori-indeksi skaalautuvuuden näytteenä, IVFFlat-vertailu ja skaalautuvuustesti lisätty
2026-12-16.

## Tarkoitus ja miksi

Projekti on portfolionäyte trainee-hakuihin, ei tuote. Sen pitää osoittaa kaksi asiaa:

1. Osaan rakentaa RAG-haun, jonka laatu mitataan ja jota parannetaan mittausten perusteella.
2. Osaan rakentaa saman yrityksen tarpeisiin niin, että tietoturva, testaus ja asiakkaiden
   tietojen erottelu on hoidettu. Oikeaa skaalautuvuutta ei tarvita, mutta rakenteesta pitää
   näkyä, miten se tehtäisiin.

Projekti toimii kahdessa vaiheessa. Hakemusvaiheessa README näyttää parissa minuutissa,
mitä projekti on ja mitä mittaukset osoittavat. Haastattelussa sen voi esitellä livenä.

## Tavoitteet

- Iso ja vaihteleva aineisto: useita kuvitteellisia yrityksiä, kymmeniä kohteita ja satoja
  tai tuhansia tekstinpaloja. Kohteiden säännöt eroavat oikeasti toisistaan.
- Haku mitataan vaiheittain, ja jokaisen parannuksen vaikutus näkyy luvuissa.
- Yritysten tiedot pidetään erillään tietokantatasolla, ja erottelu testataan.
- Selkeät tapaukset vastataan automaattisesti vain, kun deterministiset ehdot täyttyvät;
  muut kulkevat ihmisen kautta. Automaattisen vastaamisen virheet ja hyöty mitataan.
- Haun ratkaisut verrataan järjestelmällisesti ablaatiotutkimuksella, ja tuloksista
  kirjoitetaan lyhyt raportti lukuineen.
- Viive mitataan vaiheittain persentiileinä, ja hitain vaihe optimoidaan mitatusti.
- Kaikki projektiohjeet.md:n vaatimukset täyttyvät: CI, testit, DECISIONS.md, lint,
  tyyppitarkistus ja lukitut riippuvuudet.

## Ei-tavoitteet

- Julkinen livedemo verkossa. Se voidaan harkita myöhemmin staattisena sivuna.
- Laskutus, yritysten itserekisteröityminen tai muut tuoteominaisuudet.
- Integraatiot oikeisiin kanaviin, kuten Airbnb:hen tai sähköpostiin.
- Oikea skaalautuvuus tai suorituskykyoptimointi.

## Epäonnistumisen merkit (vaikka kaikki toimisi teknisesti)

- Omistaja ei pysty perustelemaan jotakin osaa haastattelussa. Jokaisen osan pitää olla
  perusteltavissa, ja isot päätökset kirjataan DECISIONS.md:hen.
- Mittaukset näyttävät hyvältä vain siksi, että aineisto on epärealistisen helppo.
- README lupaa jotain, mitä koodi ei tee.
- Vieras tai yrityksen käyttäjä saa näkyviin toisen yrityksen tai kohteen tietoja.

## Rajoitteet

- Projektiohjeet.md säilyy koskemattomana ja ohjaa työtapaa.
- Kulut pidetään pieninä. Aineiston generointi on kertaluonteinen kulu, eikä testeissä
  tehdä API-kutsuja.
- Omistajan käyttöraja on rajallinen. Työ etenee pienin, valmiiksi testatuin askelin.

## Toteutustavat ja valinnat

| Päätös | Vaihtoehdot | Valinta (omistaja) | Perustelu |
|---|---|---|---|
| Aineiston tuotanto | a) koodi generoi mallipohjista, b) kielimalli kirjoittaa kaiken, c) rakenteinen data + kielimalli kirjoittaa tekstit kerran | **c** | Teksti on realistista, ja testikysymysten oikeat vastaukset voidaan johtaa rakenteisesta datasta varmasti. Vaihtoehdossa a haku olisi epärealistisen helppo, ja vaihtoehdossa b oikeellisuutta ei voisi varmistaa. |
| Tietokanta ja haku | a) SQLite + numpy, b) PostgreSQL + pgvector, c) erillinen vektorikanta (Qdrant) | **b** | Data, vektorit ja tekstihaku ovat samassa tietokannassa. Rivitason käyttöoikeudet (RLS) erottelevat yritykset tietokantatasolla. Vaihtoehto a ei ole uskottava isolla aineistolla, ja vaihtoehdossa c on kaksi järjestelmää ylläpidettävänä. |
| Esittely | a) README + animaatio + livedemo omalta koneelta, b) julkinen demo, c) staattinen esittelysivu | **a** | Ei kuluja eikä väärinkäytön riskiä. Vaihtoehto c voidaan lisätä myöhemmin. |
| Kieli ja kehys | Python + FastAPI (säilyy) | hyväksytty | Nykyinen pohja on jo valmiina, ja ekosysteemi sopii ML- ja RAG-työhön. |
| Upotus ja uudelleenjärjestys | paikalliset bge-m3 ja bge-reranker-v2-m3 | hyväksytty | Ilmaisia, monikielisiä ja bge-m3:n tulokset on jo mitattu. Haittana hitaus CPU:lla. |
| Kieli | suomi kaikkialla / englanti kaikkialla / englanninkielinen koodi ja README, suomenkielinen aineisto ja demo | **englanti koodissa ja README:ssä, suomi aineistossa ja demossa** | Projekti aukeaa myös kansainvälisille arvioijille, ja aineisto on silti suomeksi. |
| Kielimalli | Haiku 5.5 oletuksena, vertailuna Sonnet 5.5 | hyväksytty | Edullinen. Riittävyys mitataan arvioinnilla, ja vertailu on itsessään tulos. |
| Vektori-indeksi | a) ei indeksiä (raakavoimahaku), b) HNSW, c) IVFFlat | **b käytössä; a ja c vertailussa** | Näyte skaalautuvuudesta. IVFFlat verrataan oppimisen takia. Tämän projektin datamäärällä raakavoimahaku voi olla parempi, joten vertailun tulos ja johtopäätös kirjataan README:hen. |
| Skaalautuvuustesti | a) ei testiä, b) keinotekoinen data kasvavilla määrillä | **b** | Projektin oma aineisto on liian pieni näyttämään, millä datamäärällä indeksi alkaa kannattaa. |

## Ratkaisu

### Aineisto

- **Rakenne.** Kolme kuvitteellista yritystä, joiden tyypit eroavat toisistaan:
  - mökkiyritys järven rannalla
  - kaupunkiasuntoja lyhytvuokraukseen
  - hiihtokeskuksen huoneistoja

  Jokaisella yrityksellä on 15–25 kohdetta, eli kohteita on yhteensä noin 60. Tämä on
  minun ratkaisuni. Tyypit eroavat, jotta myös sanasto ja aiheet vaihtelevat.
- **Kaksi kerrosta.** Yrityksen yhteiset säännöt ja kohdekohtaiset poikkeukset. Kun ne ovat
  ristiriidassa, kohteen sääntö voittaa. Tämä on yksi tärkeimmistä testitapauksista.
- **Rakenteinen data YAML-tiedostoissa** repossa (yritys.yaml ja kohteet/*.yaml). Kentät
  ovat arvoja, esimerkiksi `lemmikit: {sallittu: true, maksu_eur_yo: 15}`.
- **Tekstien generointi.** Generointiskripti kirjoittaa rakenteisesta datasta kielimallilla
  luontevat markdown-tekstit. Tekstit vaihtelevat tyyliltään yrityksittäin. Ne tallennetaan
  repoon, eikä skriptiä ajeta testeissä.
- **Validointi.** Generoinnin jälkeen tarkistetaan deterministisesti, että tekstissä
  esiintyvät rakenteisen datan tärkeimmät arvot, kuten hinnat ja kellonajat. Jos arvo
  puuttuu, generointi epäonnistuu.
- **Arkaluonteiset tiedot.** Ovikoodit, wifi-salasanat ja vastaavat ovat erillisessä
  taulussa. Niitä ei indeksoida, eikä niitä koskaan anneta kielimallille.

### Haku ja mittaus

- **Tekstinpalat.** Jokaisella palalla on yritys, kohde (tai tieto, että pala on yhteinen),
  aihe ja vakaa tunniste.
- **Vieraan tunnistus.** Vieras tunnistetaan varausnumerosta palvelimella, joka päättelee
  siitä yrityksen ja kohteen. Vieras ei voi itse valita kohdetunnistetta.
- **Ablaatiotutkimus.** Haun osat verrataan järjestelmällisesti ruudukkona, jossa jokainen
  yhdistelmä ajetaan samalla testijoukolla:
  - chunkkaus: otsikoittain / kiinteä koko päällekkäisyydellä / virkeikkuna
  - haku: pelkkä vektorihaku / hybridihaku (Postgresin suomenkielinen tekstihaku ja
    vektorit yhdistettynä, esimerkiksi RRF:llä)
  - uudelleenjärjestys: ei mitään / reranker (noin 50 ehdokasta, parhaat 5)

  Yhdistelmiä on 3 × 2 × 2 = 12. Rajaus kohteeseen ja yrityksen yhteisiin paloihin on
  kaikissa päällä, koska se on tietoturvaominaisuus. Sen hyöty näytetään yhdellä erillisellä
  vertailulla ilman rajausta (lähtötaso, jossa kohteet sekoittuvat). Ruudukko mittaa vain
  hakua paikallisilla malleilla, joten se on ilmainen. Kielimallilla arvioidaan vain parhaat
  2–3 yhdistelmää.
- **Oikea vastaus määritellään lähdefaktana, ei palan tunnisteena.** Testikysymyksen oikea
  vastaus on rakenteisen datan kenttä (esimerkiksi kohde 12 / lemmikit) ja sitä vastaava
  tekstikohta. Haku onnistuu, jos löydetty pala sisältää faktan. Näin mittaus toimii, vaikka
  chunkkaus vaihtuu ja palojen tunnisteet muuttuvat.
- **Hakumittarit.** Mittarit ovat alan vakiotermejä, jotka haastattelija tunnistaa.
  README selittää jokaisen yhdellä virkkeellä ennen tulostaulukkoa, ja koodissa käytetään
  luettavia nimiä (esimerkiksi `hit_rate_at_k` ja `mean_reciprocal_rank`) docstringeineen.
  - hit@1: kuinka usein oikea pala on ensimmäisenä
  - hit@5: kuinka usein oikea pala on viiden parhaan joukossa, eli kielimallille annettavissa
    paloissa
  - hit@50: kuinka usein oikea pala on rerankerin 50 ehdokkaan joukossa
  - MRR: keskiarvo arvosta 1 / oikean palan sijoitus
  - väärän kohteen osumien osuus: kuinka usein haku tarjoaa toisen kohteen sääntöjä. Tämä on
    oma, kuvaavasti nimetty mittari, koska alalla ei ole sille vakiotermiä.
- **Testikysymykset** johdetaan rakenteisesta datasta mallipohjilla ja kielimallin
  tekemillä uudelleenmuotoiluilla. Lisäksi on käsin kirjoitettu vaikeiden tapausten joukko:
  - sekaannukset kohteiden välillä
  - kysymykset, joihin aineistossa ei ole vastausta
  - prompt injection -yritykset
  - kiireelliset tapaukset
- **Vastaustason arviointi.** Arvioidaan:
  - löytyykö luonnoksesta oikea fakta (tarkistetaan deterministisesti rakenteisesta
    datasta)
  - menikö viesti oikein ihmiselle
  - kustannus per viesti

  Ajetaan sekä Haikulla että Sonnetilla.
- **Tulokset** tallentuvat tiedostoihin. Ablaatiosta ja viiveestä kirjoitetaan lyhyt
  englanninkielinen raportti `docs/reports/`-kansioon: taulukot, havainnot ja johtopäätökset.
  README näyttää tiivistelmän ja kaavion ja linkittää raporttiin.

### Viive

- **Ajanotto jokaiseen vaiheeseen:** kyselyn upotus, haku, uudelleenjärjestys, generointi
  ja koko putki erikseen. Kello on vaihdettavissa, jotta ajanoton yksikkötestit ovat
  deterministisiä.
- **Persentiilit, ei keskiarvo:** p50 kertoo tyypillisen kokemuksen, p95 ja p99 kertovat,
  milloin järjestelmä tuntuu rikkinäiseltä. Testijoukko ajetaan läpi, ja nähdään, mikä vaihe
  dominoi p95-viivettä.
- **Vertailukelpoisuus:** laitteisto kirjataan, lämmittelyajot tehdään ennen mittausta ja
  mittaukset toistetaan.
- **Tarkkuus ja nopeus yhdessä:** jokaisesta ablaatioruudukon yhdistelmästä raportoidaan
  sekä hit@5 että p95-viive, ja raportin kaavio näyttää niiden välisen kompromissin.
- **Optimointi:** hitain vaihe optimoidaan (todennäköisesti CPU:lla ajettava
  uudelleenjärjestys; keinoja esimerkiksi ehdokasmäärän pienentäminen, kevyempi malli tai
  kvantisointi). Jokaisen optimoinnin vaikutus mitataan sekä viiveeseen että tarkkuuteen.
- **TTFT (aika ensimmäiseen tokeniin) jätetään pois** (omistajan päätös). Vieras ei odota
  vastausta reaaliajassa, koska luonnos kulkee tarkistuksen tai automaattisten ehtojen
  kautta. Raportissa perustellaan, miksi mittari ei ole tässä olennainen. Erillinen
  reaaliaikainen tietopankkinäkymä, jossa TTFT olisi olennainen, on mahdollinen myöhempi
  lisäys.
- **Vektori-indeksi ja raakavoimahaku.** Haussa käytetään pgvectorin HNSW-indeksiä
  näytteenä siitä, miten haku skaalautuu. Oppimisen takia vertailussa on myös
  IVFFlat-indeksi. Kaikkia kolmea (raakavoimahaku, HNSW, IVFFlat) verrataan samalla
  testijoukolla ja samalla kohderajauksella:
  - viive (p50, p95)
  - recall: kuinka suuri osa raakavoimahaun k parhaasta löytyy indeksin kautta
  - hit@5, jotta nähdään, vaikuttaako likimääräisyys hakutulokseen
  - riittääkö tuloksia, kun kohderajaus suodattaa indeksin ehdokkaat

  Raportissa kerrotaan myös indeksien säädöt (HNSW: `m`, `ef_construction`, `ef_search`;
  IVFFlat: `lists`, `probes`) ja niiden vaikutus recalliin ja viiveeseen. Tulos ja
  johtopäätös (olisiko raakavoimahaku ollut tällä datamäärällä parempi) kirjataan
  README:hen ja viiveraporttiin.
- **Skaalautuvuustesti.** Erillinen testi keinotekoisella datalla näyttää, millä
  datamäärällä indeksi alkaa kannattaa:
  - rivimäärät esimerkiksi 10 000, 100 000 ja 1 000 000 (suurin määrä valitaan koneen
    muistin ja levytilan mukaan, ja valinta kirjataan)
  - vektorit johdetaan aineiston oikeista vektoreista pienellä satunnaisella
    muutoksella, koska täysin satunnaiset vektorit eivät muistuta oikeaa dataa ja
    vääristäisivät indeksien tuloksia
  - satunnaisuus kiinteällä siemenluvulla, jotta ajo on toistettava
  - mitataan raakavoimahaku, HNSW ja IVFFlat: viive (p50, p95), recall raakavoimahakuun
    verrattuna, indeksin rakennusaika ja koko
  - tuloksena kaavio, jossa viive datamäärän funktiona ja kohta, jossa indeksi ohittaa
    raakavoimahaun

  Testi ajetaan erikseen, ei CI:ssä. Tulokset tallennetaan repoon ja viiveraporttiin.

### Viestien käsittely

- **Putki:** hälytyssanat → haku → luonnos vain lähteistä → päätös tasosta.
  Luonnoksessa on lähdeviitteet ja tieto, voiko kysymykseen vastata aineiston perusteella.
- **Kolme tasoa:**
  1. **Automaattinen vastaus.** Lähtee vain, kun kaikki ehdot täyttyvät: ei hälytyssanoja,
     malli arvioi kysymyksen vastattavaksi, luonnoksessa on lähdeviitteet, aihe on yrityksen
     sallimalla listalla ja deterministinen faktatarkistus menee läpi. Raha-asiat,
     varausmuutokset ja valitukset eivät ole koskaan automaattisia.
  2. **Luonnos ja ihmisen vahvistus.** Kaikki muu, mihin aineistosta löytyy vastaus.
  3. **Vain ihmiselle, ilman luonnosta.** Kiireelliset tapaukset ja kysymykset, joihin
     aineistosta ei löydy vastausta.
- **Faktatarkistus.** Koodi vertaa luonnoksen hintoja, kellonaikoja ja muita lukuja kohteen
  rakenteiseen dataan. Jos luonnoksessa on luku, jota datassa ei ole, viesti ei lähde
  automaattisesti.
- **Yrityskohtaiset asetukset.** Automaattinen vastaaminen on oletuksena pois päältä, ja
  sallitut aiheet määritellään yrityksittäin.
- **Varjotila ennen käyttöönottoa.** Järjestelmä merkitsee, olisiko se lähettänyt viestin
  automaattisesti, mutta ihminen hyväksyy silti jokaisen. Mitataan, kuinka usein ihminen
  hyväksyi tällaisen luonnoksen sellaisenaan.
- **Mittarit:** automaattisesti lähtevien osuus (säästetty työ) ja virheiden osuus
  automaattisesti lähteneissä (riski). Ehtojen tiukkuus valitaan testijoukon perusteella
  tavoitteeseen, esimerkiksi nolla väärää automaattista vastausta. Injektioyritykset ja
  kohdesekaannukset kuuluvat testeihin, joita vastaan ehdot tarkistetaan.
- **Läpinäkyvyys:** kaikki lähetykset menevät audit-lokiin, ja vieraalle kerrotaan, että
  vastaus on automaattinen.
- **Luokitteluvaihe poistetaan.** Kiireellisyyden tunnistavat hälytyssanat ja luonnosmallin
  kenttä.
- **Kielimallin vastaus validoidaan skeemalla.** Virheellisestä vastauksesta tehdään
  uusintayritys. Jos sekin epäonnistuu, viesti siirtyy ihmiselle.
- **Lähdeviitteet tarkistetaan.** Viite lähteeseen, jota mallille ei annettu, poistetaan.
  Jos luonnoksessa ei ole yhtään viitettä, viesti siirtyy ihmiselle.
- **Viesti lähtee vain kahta polkua:** ihmisen hyväksyntäkutsulla tai automaattisena, kun
  kaikki ehdot täyttyvät ja yritys on kytkenyt automaattisen vastaamisen päälle.
  Tilasiirtymä on atominen.

### Tietoturva

- **Henkilökunnan kirjautuminen.** Jokainen käyttäjä kuuluu yhteen yritykseen. Tarkka
  mekanismi (istuntoeväste vai token) on toteuttajan valinta, ja se kirjataan
  DECISIONS.md:hen.
- **Rivitason käyttöoikeudet (RLS).** Postgresin RLS on käytössä kaikissa
  yrityskohtaisissa tauluissa. Sovelluksen tietokantakäyttäjä ei omista tauluja eikä ole
  pääkäyttäjä. Yritys asetetaan jokaiseen transaktioon.
- **Erottelutestit** tehdään sekä API- että tietokantatasolla. Yrityksen A käyttäjä tai
  vieras ei saa yrityksen B tietoja millään polulla.
- **Prompt injection.** Vieraan viesti on mallille dataa, ja tämä mitataan arvioinnissa.
- **Muut käytännöt:**
  - salaisuudet vain ympäristömuuttujissa
  - .env.example
  - audit-loki hyväksynnöistä
  - henkilötietoja kerätään vain tarpeellinen (vieraasta nimi ja varausnumero)

### Testaus ja CI

- **Testityypit:**
  - yksikkötestit TDD:llä: parsinta, kerrosten yhdistäminen, palastelu, mittarit,
    validointi ja putken päätöslogiikka
  - integraatiotestit oikealla Postgresilla
  - API-testit
  - Playwright-E2E-testi tarkistajan pääpolulle

  Testeissä kielimalli ja upotusmalli korvataan testiversioilla.
- **GitHub Actions** jokaisesta pushista ja pull requestista. Vaiheet:
  1. asennus lukitiedostosta
  2. ruff (lint ja formatointi)
  3. mypy
  4. pytest ja kattavuusraportti Postgres-palvelun kanssa
  5. E2E-testi omana jobinaan
- **Paikallinen tarkistus** yhdellä komennolla (`make check`).
- Dependabot on päällä.
- **Arviointi** ei kuulu CI:hin, koska se vaatii mallit ja maksaa. Se ajetaan erikseen, ja
  tulokset tallennetaan repoon.

### Esittely

- **README:n alussa:**
  - yhden virkkeen kuvaus
  - kaavio parannusportaista
  - lyhyt animaatio käytöstä
  - arkkitehtuurikuva
- **Demo-osat:** vieraan näkymä (valitse varaus ja kirjoita viesti) sekä tarkistajan
  näkymä (jono, luonnos, lähteet, hyväksyntä, merkintä varjotilan päätöksestä) sekä
  automaattisesti lähteneiden vastausten loki.
- **Demon käynnistys** onnistuu yhdellä komennolla Docker Composella.

## Nykyisen koodin kohtalo

Rakenne tehdään uudelleen. Nykyisestä koodista otetaan mukaan ideat ja ne yksittäiset palat,
jotka sopivat uuteen rakenteeseen sellaisenaan. Näitä ovat esimerkiksi hälytyssanat,
lähdeviitteiden tarkistus ja arvioinnin pohja. Vanha tietopohja ja luokitteluvaihe
poistetaan. Projektiohjeet.md säilyy.

## Toteuttajan päätettäväksi

Nämä ovat pieniä päätöksiä, ja ne kerrotaan yhdellä rivillä:

- tarkat taulut ja migraatiotyökalu
- palastelun koko
- RRF-parametrit
- kirjautumismekanismin yksityiskohdat
- käyttöliittymän toteutustapa
- testikysymysten tarkka määrä (tavoite on useita satoja)
- riippuvuuksien lukitustyökalu (ehdotus: uv)

## Vaiheistus (tarkentuu suunnitelmassa)

1. Runko: projektirakenne, CI, DECISIONS.md, Docker Compose ja Postgres (RLS mukana skeemassa alusta asti)
2. Aineisto: YAML-skeema, generointi ja validointi
3. Haku ja lähtötason mittaus
4. Ablaatioruudukko ja raportti
5. Luonnokset, kolmen tason päätös, faktatarkistus ja varjotila
6. Ajanotto, viiveanalyysi, optimointi, indeksivertailu ja skaalautuvuustesti
7. Kirjautuminen ja kattavat erottelutestit
8. Käyttöliittymä, demo ja README
