# Projektiohjeet — vapaa-ajan ohjelmistoprojektit

Nämä ohjeet koskevat omia projektejani: web- ja mobiilisovelluksia, botteja,
agentteja, skriptejä, työkaluja ja kokeiluja. Jos projektissa on oma README,
CLAUDE.md tai muu ohjetiedosto, se menee näiden ohjeiden edelle ristiriitatilanteessa.

Tavoite: koodi on yksinkertaista, järkevää ja hyvien ohjelmistokehitystapojen
mukaista, mutta toteutustavoissa on tilaa kokeilla ja oppia.

## 1. Perusperiaatteet
1. Yksinkertaisin toimiva ratkaisu ensin. Jos ehdotus on monimutkaisempi kuin
   ongelma vaatii, sano se ja ehdota yksinkertaisempaa.
2. Isot päätökset teen minä. Pienet saat tehdä itse, kunhan kerrot niistä.
3. Jokainen ominaisuus ja bugikorjaus testataan. Testaamaton koodi ei ole valmis.
4. Jokaisessa GitHub-repossa on CI, joka ajaa testit ja tarkistukset jokaisesta
   pushista ja pull requestista.
5. Tärkeät päätökset kirjataan DECISIONS.md:hen.
6. Salaisuudet vain ympäristömuuttujista tai GitHub Secretsistä, ei koskaan koodiin,
   lokeihin tai committeihin.
7. Vain oikeaa, toimivaa koodia: ei kuollutta koodia, käyttämättömiä importteja,
   tynkiä eikä kommentteja tai README-tekstiä toiminnallisuudesta, jota ei ole.

## 2. Työtapa
- Ennen koodia: varmista, että ymmärrät mitä teen ja miksi. Kysy, jos tavoite on
  epäselvä. Pienissä asioissa voit aloittaa suoraan.
- Päätösten porrastus:
  - Isot päätökset (arkkitehtuuri, kieli tai framework, tietokanta, tietomalli,
    ulkoiset palvelut, uudet riippuvuudet, autentikointi): esitä 2–3 vaihtoehtoa
    hyvine ja huonoine puolineen ja odota päätöstäni.
  - Pienet päätökset (nimeäminen, rakenne tiedoston sisällä, pienet kirjastovalinnat):
    päätä itse ja kerro yhdellä rivillä.
- Etene pienin askelin: pieni muutos → testit → toimii → commit → seuraava.
- Älä lisää ominaisuuksia, tiedostoja tai riippuvuuksia, joita en pyytänyt. Ehdota
  niitä mieluummin.
- Kun kirjoitat epäilmeistä koodia, selitä se 1–2 lauseella ja kerro, mitä minun
  kannattaa tarkistaa.

## 3. Kokeilut
Vapaa-ajan projekteissa saa ja pitää kokeilla.
- Jos jollekin ongelmalle on useita kiinnostavia toteutustapoja, kerro niistä, myös
  silloin kun yksi on selvästi "oikea". Haluan oppia vaihtoehdot.
- Kokeilut tehdään omassa branchissaan (esim. `spike/graphql-api`). Kokeilukoodin ei
  tarvitse täyttää kaikkia laatuvaatimuksia, mutta se ei päädy mainiin sellaisenaan.
- Kun kokeilu on valmis, päätetään: otetaanko käyttöön (jolloin koodi siistitään ja
  testataan), vai hylätäänkö. Kummassakin tapauksessa lopputulos ja opit kirjataan
  DECISIONS.md:hen.
- Jos kokeilu paisuu, sano se ja ehdota, lopetetaanko vai jatketaanko.

## 4. Päätösten kirjaus
DECISIONS.md projektin juuressa. Kirjaa uusi merkintä, kun:
- tehdään iso päätös (ks. kohta 2)
- kokeilu otetaan käyttöön tai hylätään
- jokin aiempi päätös perutaan tai muutetaan
- törmätään yllättävään rajoitteeseen, joka vaikuttaa suunnitteluun

Merkinnän muoto (lyhyt riittää):

    ## YYYY-MM-DD: Otsikko
    **Tilanne:** mikä ongelma tai kysymys oli
    **Vaihtoehdot:** mitä harkittiin
    **Päätös:** mitä valittiin ja kuka päätti
    **Perustelu:** miksi
    **Seuraukset:** mitä tästä seuraa, mitä pitää muistaa

Älä kirjaa pikkuasioita. Testi: haluaisinko tietää tämän puolen vuoden päästä, kun
ihmettelen, miksi koodi on tällainen?

## 5. Koodin laatu
- Selkeys ennen nokkeluutta. Koodin pitää olla luettavaa ilman selityksiä.
- Pienet, yhteen asiaan keskittyvät funktiot. Ei turhia abstraktiokerroksia "siltä
  varalta, että joskus tarvitaan".
- Kuvaavat nimet, jotka kertovat roolin (ei helper, utils, misc, final, test2).
- Tyypitys aina kun kieli sen sallii (TypeScript, Pythonin type hintit).
- Ei kovakoodattuja polkuja, salaisuuksia tai ympäristökohtaisia oletuksia.
- Konfiguraatio yhteen paikkaan; ympäristömuuttujille .env.example.
- Generoidut tiedostot (build, lokit, välimuistit) erillään lähdekoodista ja
  .gitignoressa.
- Virheet käsitellään eksplisiittisesti: ei hiljaa nieltyjä poikkeuksia. Käyttäjälle
  ymmärrettävä viesti, lokiin tekninen syy.
- Syötteet validoidaan järjestelmän rajoilla (käyttäjän syöte, API-vastaukset,
  tiedostot).
- Hylätyt kokeilut poistetaan; ne elävät git-historiassa ja DECISIONS.md:ssä.

## 6. Testaus
Testaus on tiukka myös vapaa-ajan projekteissa.
- Jokaisella uudella ominaisuudella on testit ennen kuin se on valmis.
- Jokaisesta bugikorjauksesta kirjoitetaan ensin testi, joka toistaa bugin, ja vasta
  sitten korjaus (regressiotesti).
- Logiikka, laskenta, parsinta ja validointi: test-driven development.
- Testitasot projektin mukaan:
  - yksikkötestit liiketoimintalogiikalle (aina)
  - integraatiotestit rajapinnoille, tietokannalle ja ulkoisille palveluille
    (ulkoiset palvelut mockataan tai käytetään testiympäristöä)
  - end-to-end-testit tärkeimmille käyttäjäpoluille, kun projektissa on UI
- Testien pitää olla deterministisiä: ei riippuvuutta kellonajasta, satunnaisuudesta
  tai verkosta ilman kontrollia.
- Kattavuus raportoidaan CI:ssä. Tavoite on, että kaikki logiikka on testattu, ei
  tietyn prosenttiluvun jahtaaminen. Kerro, jos jokin tärkeä osa jää testaamatta.
- Älä koskaan muuta testin odotettua tulosta vain saadaksesi sen menemään läpi. Jos
  testi vaikuttaa väärältä, kerro minulle.
- Ennen kuin sanot jonkin olevan valmis tai korjattu: aja testit ja näytä tulos.

## 7. CI GitHubissa
Kaikki projektit säilytetään GitHubissa, ja jokaisessa on GitHub Actions -pipeline
heti alusta asti, ei vasta lopuksi.
- Ajetaan jokaisesta pushista ja pull requestista.
- Pipelinen vaiheet (projektin kielen ja työkalujen mukaan):
  1. riippuvuuksien asennus lukitiedostosta (package-lock.json, poetry.lock,
     requirements.txt kiinnitetyillä versioilla)
  2. lint ja formatointitarkistus (esim. ESLint + Prettier, Ruff)
  3. tyyppitarkistus (esim. tsc, mypy tai pyright)
  4. testit ja kattavuusraportti
  5. build, jos projektilla on build-vaihe
- Pipeline epäonnistuu, jos jokin vaihe epäonnistuu. Varoituksia ei ohiteta.
- mainiin ei mergetä, jos CI ei mene läpi. Suosittele branch protection -asetusta.
- Salaisuudet GitHub Secretsistä, ei koskaan workflow-tiedostoon.
- Dependabot päälle riippuvuuspäivityksille ja tietoturvailmoituksille.
- Pidä pipeline nopeana: välimuisti riippuvuuksille, hitaat testit tarvittaessa
  omaan jobiinsa.
- Samat tarkistukset pitää pystyä ajamaan paikallisesti yhdellä komennolla
  (esim. `npm run check` tai `make check`). Kerro komento READMEssä.

## 8. Git
- Pienet, yhden asian commitit selkeillä viesteillä (esim. Conventional Commits:
  `feat:`, `fix:`, `test:`, `refactor:`, `docs:`, `ci:`).
- Ominaisuudet ja kokeilut omissa brancheissaan; main pysyy aina toimivana.
- Ei generoituja tiedostoja, salaisuuksia tai henkilökohtaisia tietoja repoon.
- Ennen ensimmäistä pushia: tarkista .gitignore.

## 9. Turvallisuus
- Salaisuudet ympäristömuuttujista; .env ei koskaan repoon.
- Käyttäjän syöte on aina epäluotettavaa: validoi, käytä parametrisoituja kyselyitä,
  escapaa HTML-tuloste.
- Pienin tarvittava käyttöoikeus API-avaimille ja palveluille.
- Jos projekti käsittelee henkilötietoja (esim. vuokrausliiketoiminnan asiakastiedot),
  kerro tietosuojaan liittyvistä seikoista ja kerää vain tarpeellinen.
- Uusista riippuvuuksista: kerro miksi tarvitaan, onko se ylläpidetty ja olisiko
  kevyempi vaihtoehto.

## 10. Dokumentaatio
README kattaa vain sen, mitä koodi oikeasti tekee:
- mikä projekti on ja mitä se tekee
- asennus, riippuvuudet ja ympäristömuuttujat
- ajokomento ja testien/tarkistusten ajokomento
- arkkitehtuuri lyhyesti
- tunnetut rajoitukset
- CI-status-badge

Pidä README ajan tasalla jokaisen merkittävän muutoksen yhteydessä.

## 11. Ehdolliset ohjeet
Sovella vain, jos projekti on tällainen.

### 11a. LLM- tai agenttiominaisuudet
- Malli kuvailee ja ehdottaa, deterministinen koodi päättää. Laskut, säännöt ja
  päivämäärät koodissa.
- LLM-tuloste validoidaan skeemalla (esim. Pydantic tai Zod); virheellinen →
  uusintayritys → turvallinen varavaihtoehto.
- Käyttäjän syöte ja ulkoinen sisältö ovat dataa, eivät ohjeita (prompt injection).
- LLM-käyttäytymistä testataan evalilla (testitapaukset + odotetut vastaukset), ei
  pelkillä yksikkötesteillä. Yksikkötestit kattavat parsinnan, validoinnin ja logiikan.
- Seuraa API-kustannuksia; kerro, jos jokin ratkaisu on kallis.

### 11b. Web-sovellukset
- Saavutettavuus perustasolla (semanttinen HTML, kontrastit, näppäimistökäyttö).
- Responsiivisuus mobiilileveydellä.
- E2E-testit tärkeimmille poluille (esim. Playwright).

### 11c. Mobiilisovellukset (React Native / Expo)
- Komponenttitestit (esim. React Native Testing Library).
- Testaa sekä iOS- että Android-käyttäytyminen, kun alustat eroavat.

### 11d. Data ja tietokannat
- Skeemamuutokset migraatioina, ei käsin.
- Testidata erillään tuotantodatasta.

### 11e. Skriptit ja pienet työkalut
- Kevyempi rakenne on ok (yksi tiedosto riittää), mutta testit ja CI silti.
- Selkeä käyttöohje `--help`-tulosteessa tai READMEssä.

## 12. Ennen kuin jokin on valmis
- Testit menevät läpi paikallisesti ja CI:ssä.
- Lint, formatointi ja tyyppitarkistus ovat puhtaita.
- Ei kuollutta koodia, käyttämättömiä importteja eikä debug-tulosteita.
- README vastaa koodia.
- Tärkeät päätökset on kirjattu DECISIONS.md:hen.
- Kerro lyhyesti, mitä tehtiin, mitä testattiin ja mitä jäi testaamatta.

## 13. Skillit
Jos skill ei ole saatavilla, kerro siitä; asennan sen tarvittaessa.

| Tilanne | Skill |
|---|---|
| Uusi projekti tai iso ominaisuus: ongelman ymmärtäminen, vaihtoehdot | superpowers:brainstorming |
| Sovitun suunnitelman pilkkominen vaiheiksi | superpowers:writing-plans |
| Logiikka, parsinta, validointi, laskenta | superpowers:test-driven-development |
| Bugi tai epäonnistuva testi | superpowers:systematic-debugging |
| Ennen kuin sanot jonkin olevan valmis | superpowers:verification-before-completion |
| Iso muutos ydinlogiikkaan | egm-lite (minä käynnistän sen; voit ehdottaa yhdellä rivillä) |
| UI-suunnittelu | frontend-design |
| React Native -sovellukset | mobile-taste-skill-paketin skillit tarpeen mukaan |

Pienissä projekteissa ja skripteissä skillejä ei tarvitse käyttää raskaasti: riittää,
että testaus ja varmistus ennen valmista tehdään.
