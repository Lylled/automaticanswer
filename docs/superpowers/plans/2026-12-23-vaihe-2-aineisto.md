# Vaihe 2: aineisto – toteutussuunnitelma

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Tavoite:** Kolmen kuvitteellisen yrityksen ja 60 kohteen aineisto: tarkistettu rakenteinen
data YAML:ssä ja siitä kielimallilla kerran kirjoitetut suomenkieliset tekstit, joiden faktat
koodi on tarkistanut.

**Arkkitehtuuri:** YAML luetaan tiukkoihin Pydantic-malleihin. Jokaisella aiheella (lemmikit,
sauna jne.) on omat tyypitetyt kentät. Kohteen aihe korvaa yrityksen saman aiheen kokonaan.
Generointi pyytää kielimallilta yhden markdown-tekstin yritystä ja kohdetta kohti ja hyväksyy
sen vain, kun deterministinen tarkistus löytää tekstistä kaikki faktat eikä yhtään ylimääräistä
lukua.

**Teknologiat:** Python 3.12, Pydantic 2, PyYAML, anthropic-SDK (2.x), pytest.

**Suunnitelma (spec):** `docs/superpowers/specs/2026-12-09-rag-alusta-design.md`, osio
"Aineisto". Lue myös `CLAUDE.md` ja `projektiohjeet.md`.

## Omistajan päätökset tähän vaiheeseen (2026-12-23)

- **Tietomalli:** tyypitetyt aiheet Pydantic-malleina, ei vapaita avain-arvo-faktoja.
- **Yhdistäminen:** kohteen sääntö korvaa yrityksen saman aiheen säännön kokonaan, ei kenttä kerrallaan.
- **Kohdedata:** skripti kiinteällä siemenluvulla ja lisäksi käsin kirjoitetut vaikeat tapaukset.
- **Pakolliset aiheet:** omistajan lista vieraiden kysymyksistä, ks. "Kysymykset, jotka aineiston pitää kattaa".
- **Avoinna, päätetään tehtävässä 6 koe-erän jälkeen:** kirjoittaako tekstit Haiku 5.5 vai Sonnet 5.5.

## Toteuttajan pienet päätökset

- Aineisto on kansiossa `corpus/`. `.gitignore`n vanha rivi `data/` poistetaan.
- YAML-avaimet ovat suomeksi (aineisto), Pythonin nimet englanniksi. Ne yhdistetään Pydanticin aliaksilla.
- Hinnat ovat kokonaisia euroja (0–999). Pyöristys- ja desimaalipilkkuongelmia ei synny.
- Tekstin jokaisen aiheen alussa on merkki `<!-- aihe: lemmikit -->`. Se rajaa tarkistuksen
  oikeaan kappaleeseen ja antaa vaiheessa 3 palalle aiheen. Otsikot saavat silti vaihdella.
  Merkki poistetaan ennen indeksointia (vaihe 3), jottei se auta hakua.
- Ovikoodeja ja wifi-salasanoja ei tule aineistoon lainkaan. Skeema hylkää ne. Vaiheessa 3
  ne luodaan omaan tauluunsa tietokantaan ladattaessa.
- Aineisto ladataan tietokantaan vasta vaiheessa 3. Tämä vaihe ei muuta skeemaa.

## Kysymykset, jotka aineiston pitää kattaa

Omistajan lista (2026-12-23). Vaiheen 3 testikysymykset johdetaan samoista kentistä.

| Vieraan kysymys | Aihe ja kentät |
|---|---|
| Saako lemmikin tuoda, mitä se maksaa? | `lemmikit` |
| Milloin sisään ja ulos? | `saapuminen.alkaen`, `lahto.viimeistaan` |
| Voiko tulla aikaisemmin, kuinka paljon ja mihin hintaan? | `saapuminen.aikainen_*` |
| Voiko olla pidempään, kuinka pitkään ja mihin hintaan? | `lahto.myohainen_*` |
| Kuinka myöhään saa kirjautua sisään? | `saapuminen.takaraja`, `saapuminen.takaraja_klo` |
| Miten kirjaudutaan, mistä avain haetaan, minne se jätetään? | `avaimet` |
| Onko parkkipaikkaa, mahtuuko useampi auto, pitääkö varata, maksaako, onko laturia? | `pysakointi` |
| Voiko tulla ylimääräisiä henkilöitä, mitä se maksaa? | `lisavieraat` |
| Löytyykö vauvansänky tai syöttötuoli? | `lapset` |
| Missä ulkoroskikset ovat? | `jatteet` |
| Pitääkö siivota itse, mitä pitää tehdä lähtiessä? | `loppusiivous` |
| Löytyykö lakanat ja pyyhkeet? | `liinavaatteet` |
| Saako erilliset sängyt? | `vuoteet` |
| Onko wifi, kuinka nopea, maksaako se, mistä salasana löytyy? | `internet` |
| Onko televisio, onko se älytelevisio? | `televisio` |
| Onko lakanat ja pyyhkeet pesty hajusteettomasti? | `liinavaatteet.hajusteeton_pesu` |
| Löytyykö silitysrauta tai hiustenkuivaaja? | `varusteet` |

## Globaalit rajoitteet

- Koodi, tunnisteet, DECISIONS.md ja README englanniksi. Aineisto suomeksi.
- Kolme yritystä: mökkiyritys järven rannalla, kaupunkiasuntoja lyhytvuokraukseen,
  hiihtokeskuksen huoneistoja. Kullakin 20 kohdetta (spec: 15–25).
- Ei API-kutsuja testeissä eikä CI:ssä. Kielimalli korvataan testeissä `FakeWriter`illa.
- Maksullinen ajo vain omistajan luvalla. API-avain vain ympäristömuuttujasta.
- Kaikki yritykset, osoitteet ja yhteystiedot ovat keksittyjä: sähköpostit päätteellä
  `.example`, puhelinnumerot alkavat `000`.
- `make check` puhtaana ennen jokaista commitia. Commit-viestit suomeksi, Conventional Commits.

## Tarkistuksen painopisteet (Review Focus)

1. **Kellonaika ilman lainausmerkkejä.** PyYAML lukee `22:00`:n lukuna 1320 (kokeiltu
   2026-12-23). Lataus hylkää sen ja neuvoo lisäämään lainausmerkit. (Tehtävä 1)
2. **Sama avain kahdesti YAML:ssä.** PyYAML käyttää hiljaa jälkimmäistä. Lataus hylkää
   tiedoston ja kertoo avaimen ja rivin. (Tehtävä 1)
3. **Oikea luku väärässä aiheessa tai osana toista lukua.** Pysäköinnin 15 € ei kelpaa
   lemmikkimaksuksi, eikä 15 löydy luvuista 115 tai 15,50. (Tehtävä 4)
4. **YAML:ää muutetaan, mutta tekstiä ei generoida uudelleen.** Tekstissä on tiiviste
   lähdedatasta, ja CI epäonnistuu, jos se ei täsmää. (Tehtävät 5 ja 6)
5. **Generointi katkeaa kesken.** Valmiit tekstit säilyvät, uusi ajo tekee vain puuttuvat
   eikä maksa valmiista uudelleen, eikä hylättyä tekstiä kirjoiteta levylle. (Tehtävä 5)

---

## Tiedostorakenne

| Tiedosto | Vastuu |
|---|---|
| `src/guest_rag/corpus/models.py` | Aiheiden, yrityksen ja kohteen Pydantic-mallit |
| `src/guest_rag/corpus/loader.py` | YAML-tiedostojen luku ja koko aineiston tarkistus |
| `src/guest_rag/corpus/rules.py` | Yrityksen ja kohteen sääntöjen yhdistäminen |
| `src/guest_rag/corpus/properties.py` | Kohteiden arvonta siemenluvulla, komento `make corpus-properties` |
| `src/guest_rag/corpus/facts.py` | Faktat malleista ja niiden etsiminen tekstistä |
| `src/guest_rag/corpus/writer.py` | `TextWriter`-protokolla ja Claude-toteutus |
| `src/guest_rag/corpus/texts.py` | Kehote, uusintayritykset, tallennus, komento `make corpus-texts` |
| `corpus/<yritys>/yritys.yaml` | Yrityksen tiedot, yhteiset säännöt ja tekstien tyyli |
| `corpus/<yritys>/kohteet/<kohde>.yaml` | Kohteen tiedot ja poikkeukset |
| `corpus/<yritys>/tekstit/yritys.md`, `tekstit/kohteet/<kohde>.md` | Generoidut tekstit |
| `tests/corpus/` | Testit moduuleittain sekä `test_committed_corpus.py` |

Tiedostonimi ilman päätettä on yrityksen tai kohteen vakaa tunniste (`slug`, `[a-z0-9-]+`).

---

### Tehtävä 1: Skeema ja YAML-lataus

**Files:**
- Create: `src/guest_rag/corpus/__init__.py`, `models.py`, `loader.py`, `tests/corpus/__init__.py`, `tests/corpus/test_models.py`, `tests/corpus/test_loader.py`
- Modify: `pyproject.toml`, `uv.lock` (`uv add pydantic pyyaml`, `uv add --dev types-PyYAML`), `.gitignore`

**Interfaces – Produces:**
- `class Topic(StrEnum)`: arvot alla olevan taulukon YAML-avaimet
- Jokaiselle aiheelle malli (`PetsRule` jne.); `TopicRule` on niiden yhteinen kantaluokka
- `class Rules(CorpusModel)`: jokainen aihe valinnainen kenttä; `Rules.items() -> list[tuple[Topic, TopicRule]]` antaa asetetut aiheet `Topic`in järjestyksessä
- `class Company`: `slug, name, type: CompanyType, description, style, contact: Contact, rules: Rules`
- `class Property`: `slug, name, origin: Origin, address, max_guests, bedrooms, description, rules: Rules`
- `class CompanyType(StrEnum)`: `mokit`, `kaupunkiasunnot`, `hiihtokeskus`; `class Origin(StrEnum)`: `kasin`, `generoitu`
- `@dataclass(frozen=True) class CompanyCorpus: company: Company; properties: list[Property]; directory: Path`
- `load_company(directory: Path) -> CompanyCorpus`, `load_corpus(root: Path) -> list[CompanyCorpus]`, `class CorpusError(Exception)`, `CORPUS_DIR: Path`

`CorpusModel` on `BaseModel` asetuksilla `extra="forbid", strict=True, frozen=True`.

| Topic (YAML-avain) | Malli | Kentät |
|---|---|---|
| `saapuminen` | `ArrivalRule` | `alkaen`: kellonaika, `takaraja`: bool, `takaraja_klo`: kellonaika?, `aikainen_mahdollinen`: bool, `aikainen_aikaisintaan`: kellonaika?, `aikainen_maksu_eur`: hinta? |
| `lahto` | `DepartureRule` | `viimeistaan`: kellonaika, `myohainen_mahdollinen`: bool, `myohainen_viimeistaan`: kellonaika?, `myohainen_maksu_eur`: hinta? |
| `avaimet` | `KeysRule` | `tapa`: `koodilukko`/`avainboksi`/`vastaanotto`, `nouto`: paikka?, `palautus`: paikka? |
| `lemmikit` | `PetsRule` | `sallittu`: bool, `maksu_eur_yo`: hinta?, `enintaan`: 1–9? |
| `lisavieraat` | `ExtraGuestsRule` | `sallittu`: bool, `enintaan`: 1–9?, `maksu_eur_hlo_yo`: hinta? |
| `lapset` | `ChildrenRule` | `vauvansanky`: bool, `syottotuoli`: bool |
| `vuoteet` | `BedsRule` | `erotettavissa`: bool, `pyydettava_etukateen`: bool? |
| `liinavaatteet` | `LinenRule` | `lakanat_sisaltyy`: bool, `pyyhkeet_sisaltyy`: bool, `hajusteeton_pesu`: bool, `maksu_eur_hlo`: hinta? |
| `loppusiivous` | `CleaningRule` | `tapa`: `sisaltyy`/`itse_tai_maksu`/`itse`, `maksu_eur`: hinta?, `lahtotehtavat`: lista arvoista `astiat`, `roskat`, `lakanat`, `imurointi` |
| `jatteet` | `WasteRule` | `paikka`: `piha`/`jatekatos`/`parkkipaikka`/`kellari` |
| `pysakointi` | `ParkingRule` | `paikkoja`: 0–9, `varattava_etukateen`: bool?, `maksu_eur_vrk`: hinta?, `sahkoauton_lataus`: bool? |
| `sauna` | `SaunaRule` | `tyyppi`: `oma`/`yhteinen`/`ei`, `maksu_eur_kerta`: hinta? |
| `hiljaisuus` | `QuietHoursRule` | `alkaa`, `paattyy`: kellonaika |
| `peruutus` | `CancellationRule` | `maksuton_viimeistaan_vrk`: 1–90, `myohainen_veloitus_prosentti`: 1–100 |
| `internet` | `InternetRule` | `saatavilla`: bool, `nopeus_mbit`: 1–999?, `maksu_eur_vrk`: hinta?, `salasana_loytyy`: `viesti`/`opaskansio`/`reitittimen_tarra`? |
| `televisio` | `TelevisionRule` | `tyyppi`: `alytelevisio`/`tavallinen`/`ei` |
| `varusteet` | `EquipmentRule` | `silitysrauta`: bool, `hiustenkuivaaja`: bool |
| `polttopuut` | `FirewoodRule` | `sisaltyy`: bool, `maksu_eur_sakki`: hinta? |
| `vene` | `BoatRule` | `kaytettavissa`: bool, `maksu_eur_vrk`: hinta? |
| `suksisailytys` | `SkiStorageRule` | `saatavilla`: bool, `maksu_eur_vrk`: hinta? |

`?` = pakollinen, kun palvelu on tarjolla (ja `sisaltyy`-kentillä silloin, kun se ei sisälly),
muuten kielletty. Hinta 0 tarkoittaa maksutonta, joten puuttuva hinta ei jää tulkinnanvaraiseksi.
Avaimen paikka on `avainboksi`/`vastaanotto`/`keittion_poyta`/`postiluukku`, pakollinen aina
paitsi `koodilukko`lla, jolloin se on kielletty. `loppusiivous.maksu_eur` on vain tavalla
`itse_tai_maksu`, ja `liinavaatteet.maksu_eur_hlo` vain, kun lakanat tai pyyhkeet eivät sisälly.

Aikaistus ja takaraja ovat samassa aiheessa saapumisajan kanssa (ja myöhennys lähdön kanssa),
koska kohde korvaa aiheen kokonaan. Näin yrityksen aikaistus ei voi jäädä voimaan ristiriitaan
kohteen oman saapumisajan kanssa. Malli vaatii: `aikainen_aikaisintaan` < `alkaen` <
`takaraja_klo` ja `viimeistaan` < `myohainen_viimeistaan`.
`Contact`: `puhelin` (`^000 \d{3} \d{4}$`), `sahkoposti` (pääte `.example`).

- [x] **Step 1: Kirjoita epäonnistuvat testit**

`test_models.py`:
- `test_allowed_pets_require_fee_and_limit`: `{"sallittu": True}` → `ValidationError`; `{"sallittu": True, "maksu_eur_yo": 0, "enintaan": 2}` kelpaa.
- `test_forbidden_pets_reject_fee`: `{"sallittu": False, "maksu_eur_yo": 15}` → virhe.
- `test_cleaning_fee_only_when_guest_can_buy_it`: `sisaltyy` ja `itse` hylkäävät maksun, `itse_tai_maksu` vaatii sen.
- `test_early_arrival_needs_time_and_fee`, `test_late_departure_needs_time_and_fee`: mahdollinen ilman aikaa tai hintaa → virhe; ei mahdollinen mutta hinta annettu → virhe.
- `test_arrival_times_must_be_in_order`: aikaisintaan 17:00 ja alkaen 16:00, takaraja 15:00 ja alkaen 16:00 → virhe; vastaava lähdölle.
- `test_arrival_deadline_requires_time_only_when_set`.
- `test_code_lock_rejects_key_places_and_others_require_them`.
- `test_linen_fee_required_when_sheets_or_towels_missing`.
- `test_no_parking_spaces_rejects_details`, `test_no_sauna_rejects_fee`.
- `test_conditional_fields_of_other_topics` parametrisoituna: internet, polttopuut, vene, suksisäilytys, lisävieraat, vuoteet; kelvollinen ja ristiriitainen arvo kustakin.
- `test_clock_time_rejects_integer`: `{"alkaa": 1320, "paattyy": "07:00"}` → virheessä teksti `quote the time`.
- `test_clock_time_rejects_invalid_text`: `"24:30"`, `"7:00"`, `"klo 22"`.
- `test_price_rejects_float_text_and_out_of_range`: `15.5`, `"15"`, `-1`, `1000`.
- `test_secret_fields_are_rejected`: kohde, jossa `ovikoodi: "1234"`, ja internet, jossa `salasana: "x"` → virhe.
- `test_rules_items_keep_topic_order`.

`test_loader.py` (tiedostot `tmp_path`iin):
- `test_load_company_reads_company_and_properties_sorted_by_slug`.
- `test_unquoted_time_is_rejected_with_file_and_field`: YAML `alkaa: 22:00`; viestissä tiedostonimi, `hiljaisuus.alkaa` ja `quote the time`.
- `test_duplicate_key_is_rejected`: `lemmikit:` kahdesti; viestissä avain ja rivinumero.
- `test_invalid_yaml_and_empty_file_raise_corpus_error`.
- `test_all_invalid_files_are_reported_together`: kaksi rikkinäistä tiedostoa, molempien nimet viestissä.
- `test_duplicate_property_name_in_company_is_rejected`.
- `test_bad_slug_is_rejected`: `Iso Mökki.yaml`.
- `test_missing_company_file_is_rejected`, `test_missing_corpus_directory_is_rejected`.

- [x] **Step 2:** `uv run pytest tests/corpus -v` → FAIL (moduuli puuttuu).
- [x] **Step 3: Toteuta `models.py`.** Kellonaika on `Annotated[time, BeforeValidator(...)]`, joka hyväksyy vain muodon `HH:MM`. Ehdolliset kentät tarkistaa `model_validator(mode="after")` yhteisellä apufunktiolla.
- [x] **Step 4: Toteuta `loader.py`.** `yaml.SafeLoader`in aliluokka hylkää toistuvat avaimet `construct_mapping`issa. `slug` tulee tiedostonimestä (yrityksellä kansiosta), ei YAML:stä. `CORPUS_DIR` päätellään kuten `MIGRATIONS_DIR`.
- [x] **Step 5:** `make check` → kaikki läpi.
- [x] **Step 6: Commit** `feat: aineiston skeema ja YAML-lataus`

### Tehtävä 2: Sääntöjen yhdistäminen

**Files:** Create: `src/guest_rag/corpus/rules.py`, `tests/corpus/test_rules.py`

**Interfaces:**
- Consumes: `Rules`, `Topic`, `TopicRule`
- Produces: `class Source(StrEnum)`: `company`, `property`; `@dataclass(frozen=True) class ResolvedRule: topic: Topic; rule: TopicRule; source: Source`; `resolve_rules(company: Rules, prop: Rules) -> dict[Topic, ResolvedRule]`

`source` tarvitaan vaiheessa 3: se kertoo, kummasta tekstistä oikea vastaus löytyy.

- [x] **Step 1: Kirjoita epäonnistuvat testit**
  - `test_property_rule_wins`: yritys sallii lemmikit (15 €, 2 kpl), kohde kieltää → `sallittu is False`, lähde `property`.
  - `test_property_rule_replaces_whole_topic`: yritys 15 € ja 2 kpl, kohde 25 € ja 1 kpl → täsmälleen kohteen sääntö.
  - `test_company_rule_applies_when_property_is_silent`: lähde `company`.
  - `test_property_only_topic_is_included`.
  - `test_topic_missing_from_both_is_absent`: avain puuttuu, eli kysymykseen ei voi vastata.
- [x] **Step 2:** `uv run pytest tests/corpus/test_rules.py -v` → FAIL.
- [x] **Step 3: Toteuta `resolve_rules`.**
- [x] **Step 4:** `make check` → läpi.
- [x] **Step 5: Commit** `feat: kohteen sääntö voittaa yrityksen säännön`

### Tehtävä 3: Yritykset, vaikeat tapaukset ja kohteiden arvonta

**Files:**
- Create: `corpus/{jarvenranta-mokit,kaupunkikodit,tunturihuoneistot}/yritys.yaml`, 4 käsin kirjoitettua kohdetta kullekin, `src/guest_rag/corpus/properties.py`, `tests/corpus/test_properties.py`, `tests/corpus/test_committed_corpus.py`
- Modify: `Makefile` (`corpus-properties`)

**Interfaces:**
- Consumes: `load_company`, `load_corpus`, `Property`, `Rules`, `Origin`
- Produces: `SEED = 20261223`; `generate_properties(company: Company, seed: int, count: int, taken_names: set[str]) -> list[Property]`; `write_properties(directory: Path, properties: list[Property]) -> None`; `main() -> int`

**Yritysten yhteiset säännöt.** Kaikilla on taulukon 17 ensimmäistä aihetta (`saapuminen` –
`varusteet`), joten jokaiseen omistajan listan kysymykseen löytyy vastaus joka kohteelle. Arvot
eroavat yritysten välillä, ja avaimen luovutustapa on jokaisella eri. Lisäksi mökeillä on `polttopuut` ja `vene`, hiihtokeskuksella
`suksisailytys`. Puuttuvat aiheet ovat tarkoituksellisia: niistä tulee kysymyksiä, joihin ei
ole vastausta. `style` on 1–2 virkettä: mökit lämmin ja puhutteleva, kaupunkiasunnot lyhyt ja
asiallinen, hiihtokeskus esitemäinen ja pidempi.

**Käsin kirjoitetut tapaukset, samat neljä jokaiselle yritykselle (`alkupera: kasin`):**

| Tapaus | Sisältö |
|---|---|
| Lähes sama nimi, osa 1 | esim. "Haapala"; lemmikit sallittu, oma maksu |
| Lähes sama nimi, osa 2 | esim. "Haapalahti"; lemmikit kielletty, muu mahdollisimman samanlaista |
| Monta poikkeusta | vähintään 8 aihetta poikkeaa yrityksen säännöistä |
| Ei poikkeuksia | `saannot: {}`; kaikki tulee yritykseltä |

**Arvonta:** 16 kohdetta yritystä kohti. Jokainen poikkeaa yrityksen säännöistä 3–7 aiheessa, ja
poikkeavan säännön on erottava yrityksen säännöstä. Nimet ja kadut tulevat yritystyypin
listoista (vähintään 16 nimeä). Aiheet arvotaan vain niistä, jotka sopivat yritystyyppiin.

- [x] **Step 1: Kirjoita epäonnistuvat testit `test_properties.py`**
  - `test_same_seed_gives_same_properties` ja `test_different_seed_gives_different_properties`.
  - `test_every_override_differs_from_company_rule`.
  - `test_each_property_overrides_three_to_seven_topics`.
  - `test_names_are_unique_and_avoid_taken_names`.
  - `test_too_many_properties_raises`: määrä yli nimilistan → `CorpusError`.
  - `test_written_files_load_back_equal`: kirjoitus ja luku antavat samat oliot (kellonajat lainausmerkeissä).
  - `test_write_never_overwrites_handwritten_file`: sama slug, `alkupera: kasin` → `CorpusError`, tiedosto ennallaan.
- [x] **Step 2:** `uv run pytest tests/corpus/test_properties.py -v` → FAIL.
- [x] **Step 3: Toteuta `properties.py`.** Oma `random.Random(f"{seed}:{company.slug}")` yritystä kohti, jottei yhden yrityksen muutos vaikuta muihin.
- [x] **Step 4: Kirjoita kolme `yritys.yaml`-tiedostoa ja 12 kohdetta käsin,** aja `make corpus-properties`.
- [x] **Step 5: Kirjoita `test_committed_corpus.py`**
  - `test_three_companies_with_twenty_properties_each`.
  - `test_generated_properties_match_the_generator`: `generate_properties(..., SEED, 16, ...)` == repossa olevat `generoitu`-kohteet.
  - `test_handwritten_cases_exist`: joka yrityksellä yksi kohde ilman poikkeuksia ja yksi, jolla niitä on vähintään 8.
  - `test_each_company_lacks_at_least_one_topic`.
  - `test_owner_question_topics_are_answerable_for_every_property`: `resolve_rules` antaa jokaiselle kohteelle kaikki omistajan listan aiheet.
  - `test_yes_and_no_answers_both_occur`: jokaisen omistajan listan bool-kentän molemmat arvot esiintyvät aineistossa.
- [x] **Step 6:** `make check` → läpi. Omistaja silmäilee yritystiedostot ja muutaman kohteen.
- [x] **Step 7: Commit** `feat: kolme yritystä ja 60 kohdetta`

### Tehtävä 4: Faktat ja tekstin tarkistus

**Files:** Create: `src/guest_rag/corpus/facts.py`, `tests/corpus/test_facts.py`

**Interfaces:**
- Consumes: mallit tehtävästä 1
- Produces:
  - `class FactKind(StrEnum)`: `euro`, `time`, `days`, `percent`, `mbit`, `count`, `literal`, `choice`, `flag`
  - `@dataclass(frozen=True) class Fact: section: str; field: str; value: int | str | bool | time | StrEnum; kind: FactKind`
  - `company_facts(company: Company) -> list[Fact]`, `property_facts(prop: Property) -> list[Fact]`
  - `split_sections(text: str) -> dict[str, str]` (merkin aihe → kappale)
  - `check_text(text: str, facts: list[Fact], allowed_text: str = "") -> list[str]` (tyhjä lista = kelpaa)

`section` on aiheen avain tai `perustiedot` (kohde: osoite, vieraiden ja makuuhuoneiden määrä) tai
`yhteystiedot` (yritys). Kohteen teksti sisältää vain kohteen omat tiedot ja poikkeukset.
Yrityksen säännöt ovat vain yrityksen tekstissä, joten haun on löydettävä oikea kerros.

Hyväksytyt muodot, kun arvo on 15 tai 16:00: euro `15 €`, `15€`, `15 euroa` (taivutukset); aika
`16.00`, `16:00`, `klo 16`, `kello 16`; `days` luku + `vrk`/`vuorokau…`/`päiv…`; `percent` luku +
`%`/`prosent…`; `mbit` luku + `Mbit`; `count` pelkkä luku; `literal` täsmälleen sama teksti.
Hinta 0 on `maksut…`/`ilmai…`/`veloituksetta`.

`choice` (avaimen paikka, siivoustapa, roskisten paikka, saunan ja television tyyppi, wifi-salasanan paikka, lähtötehtävät): jokaisella
arvolla on sanavartalot, joista jonkin pitää esiintyä, esim. `jatekatos` → `jätekatos`,
`jätekatoks`. Vartalot tarvitaan, koska suomessa sana taipuu.

`flag`: jokaisella kentällä on avainsana, esim. `syottotuoli` → `syöttötuol`. Epätosi vaatii
virkkeen, jossa on avainsana ja kieltosana (`ei`, `eivät`, `kielletty`, `ilman`, `erikseen`).
Tosi vaatii virkkeen, jossa on avainsana ilman kieltosanaa. Näin "vauvansänky löytyy,
syöttötuolia ei ole" tarkistetaan oikein kumpaankin suuntaan.

**Tarkistus ei huomaa** kahta samanlaista arvoa vaihtaneina paikkaa samassa kappaleessa
(esim. saapumisaika ja takaraja) eikä kaikkia harhaanjohtavia sanamuotoja. Siksi omistaja
lukee otoksen tehtävässä 6.

**Tarkennukset toteutuksessa (2026-12-24):** kielto tarkistetaan lauseittain eikä virkkeittäin,
jotta yllä oleva vauvansänkyesimerkki toimii. Arvot "ei saunaa", "ei televisiota", 0 autopaikkaa ja
0 makuuhuonetta tarkistetaan kieltona. "Ilman lisämaksua" tarkoittaa maksutonta, ei kieltoa.
Tarkistus ei myöskään huomaa tekstiä, joka sekä kertoo faktan oikein että kiistää sen.

- [x] **Step 1: Kirjoita epäonnistuvat testit**
  - `test_accepted_forms` parametrisoituna kaikilla yllä olevilla muodoilla.
  - `test_number_inside_other_number_does_not_count`: fakta 15 €, teksti `115 €`, `15,50 €`, `0,15 €` → virhe.
  - `test_fact_in_wrong_section_does_not_count`: 15 € vain pysäköinnin kappaleessa, fakta lemmikeissä → virhe.
  - `test_wrong_unit_does_not_count`: fakta 14 vrk, teksti `14 €`.
  - `test_unknown_number_is_reported`: ylimääräinen `20 €` → virheessä `20`.
  - `test_numbers_from_allowed_text_are_accepted_in_basics`: osoite `Rantatie 12` kelpaa kappaleessa `perustiedot`, ei muualla.
  - `test_missing_duplicate_and_unexpected_sections_are_reported`.
  - `test_text_before_first_marker_may_not_contain_numbers`.
  - `test_flags_are_checked_per_keyword`: vauvansänky tosi ja syöttötuoli epätosi; oikea teksti kelpaa, päinvastainen hylätään.
  - `test_choice_accepts_inflected_forms`: `jätekatoksessa`, `vastaanotosta`, `keittiön pöydälle`; väärä paikka hylätään.
  - `test_fragrance_free_wording`: "pesty hajusteettomasti" ja "pesty ilman hajusteita" ovat tosi, vaikka jälkimmäisessä on sana "ilman"; "pesuaine on hajustettua" on epätosi.
  - `test_every_choice_and_flag_has_a_pattern`.
  - `test_zero_price_requires_free_wording`.
  - `test_every_rule_field_becomes_a_fact`: käy läpi kaikkien aihemallien kentät, jottei uusi kenttä jää tarkistuksen ulkopuolelle.
- [x] **Step 2:** `uv run pytest tests/corpus/test_facts.py -v` → FAIL.
- [x] **Step 3: Toteuta `facts.py`.** Lukujen rajat tarkistetaan ympäröivillä merkeillä (`(?<![\d.,:])` ja vastaava loppuun). Virkkeen lopettava piste ei saa hylätä lukua.
- [x] **Step 4:** `make check` → läpi.
- [x] **Step 5: Commit** `feat: tekstien faktojen deterministinen tarkistus`

### Tehtävä 5: Tekstien generointi

**Files:**
- Create: `src/guest_rag/corpus/writer.py`, `src/guest_rag/corpus/texts.py`, `tests/corpus/test_writer.py`, `tests/corpus/test_texts.py`
- Modify: `pyproject.toml`, `uv.lock` (`uv add anthropic`), `Makefile` (`corpus-texts`), `.env.example` (rivi `# ANTHROPIC_API_KEY=`)

**Interfaces:**
- Consumes: `CompanyCorpus`, `load_corpus`, `check_text`, `company_facts`, `property_facts`
- Produces:
  - `@dataclass(frozen=True) class Completion: text: str; input_tokens: int; output_tokens: int`
  - `class TextWriter(Protocol)`: `model: str`; `write(self, system: str, prompt: str) -> Completion`
  - `class WriterError(Exception)`; `class ClaudeWriter` (`__init__(self, client: anthropic.Anthropic, model: str)`)
  - `@dataclass(frozen=True) class TextJob: path: Path; prompt: str; system: str; facts: list[Fact]; allowed_text: str; source_hash: str`
  - `build_jobs(corpus: CompanyCorpus, out_dir: Path) -> list[TextJob]`
  - `text_problems(job: TextJob) -> list[str]` (tarkistaa levyllä olevan tekstin; puuttuva tiedosto on ongelma)
  - `generate(job: TextJob, writer: TextWriter, max_attempts: int = 3) -> Completion` (tokenit kaikista yrityksistä yhteensä)
  - `main(argv: list[str] | None = None, writer: TextWriter | None = None) -> int`

Komento: `python -m guest_rag.corpus.texts --model claude-haiku-5-5 [--only SLUG ...] [--out DIR] [--dry-run]`.
Tiedoston alussa on otsake: `model`, `source_sha256`. Tiiviste lasketaan mallin
JSON-muodosta (avaimet järjestyksessä) ja yrityksen `style`-kentästä, joten YAML:n muotoilu ei vaikuta siihen.

**Kehotteen vaatimukset:** kirjoita suomeksi yrityksen tyylillä; käytä täsmälleen annettuja
aiheita ja merkkejä; kirjoita jokainen luku numeroin ja yksikön kanssa, kellonajat muodossa
`16.00`; älä keksi lukuja, palveluita tai sääntöjä; älä mainitse aiheita, joita ei annettu; ei
numeroituja luetteloita; ei ovikoodeja eikä salasanoja: ovikoodi lähetetään ennen saapumista, ja wifi-salasanasta kerrotaan vain annettu paikka.

- [x] **Step 1: Kirjoita epäonnistuvat testit**

`test_writer.py` (SDK-asiakkaan tilalla testiolio, ei verkkoa):
- `test_returns_text_blocks_and_usage`: thinking-lohko ohitetaan, tekstilohko palautetaan.
- `test_unfinished_answer_raises`: `stop_reason` `max_tokens` ja `refusal` → `WriterError`.
- `test_api_errors_become_writer_error`: `anthropic.APIConnectionError` → `WriterError`.

`test_texts.py` (`FakeWriter` palauttaa listasta seuraavan vastauksen ja tallentaa kehotteet):
- `test_valid_text_is_saved_with_header`, sen jälkeen `text_problems(job) == []`.
- `test_invalid_text_is_retried_with_problems_in_prompt`: 1. vastauksesta puuttuu hinta, 2. kelpaa → 2 kutsua, toisessa kehotteessa puute nimeltä, tokenit laskettu yhteen.
- `test_gives_up_after_three_attempts_and_writes_nothing`: `WriterError`, tiedostoa ei ole.
- `test_failed_regeneration_keeps_old_file`.
- `test_second_run_skips_valid_texts`: toinen ajo tekee 0 kutsua.
- `test_changed_yaml_makes_text_stale`: hinta muuttuu → `text_problems` kertoo vanhentuneesta tekstistä, ajo generoi vain sen.
- `test_yaml_formatting_does_not_change_hash`.
- `test_one_failed_document_does_not_stop_the_rest`: loput kirjoitetaan, paluuarvo 1, epäonnistunut slug tulosteessa.
- `test_dry_run_makes_no_calls_and_lists_documents`.
- `test_property_prompt_does_not_contain_company_rules`.

- [x] **Step 2:** `uv run pytest tests/corpus/test_writer.py tests/corpus/test_texts.py -v` → FAIL.
- [x] **Step 3: Toteuta `writer.py`.** `client.messages.create(model=..., max_tokens=16000, output_config={"effort": "medium"}, system=..., messages=...)`. Ajattelua ei säädetä (oletus on mukautuva). SDK hoitaa verkkovirheiden uusinnat. Virheet otetaan kiinni luokittain, ja viestiin tulee virheluokka, ei avainta.
- [x] **Step 4: Toteuta `texts.py`.** Tiedosto kirjoitetaan väliaikaisen tiedoston ja `Path.replace`n kautta vasta hyväksynnän jälkeen. Ajon lopuksi tulostetaan kutsut ja tokenit.
- [x] **Step 5:** `make check` → läpi ilman API-avainta.
- [x] **Step 6: Commit** `feat: tekstien generointi kielimallilla`

### Tehtävä 6: Koe-erä, koko ajo ja dokumentaatio

**Maksullinen tehtävä.** Tekstejä on 63 (3 yritystä + 60 kohdetta). Arvio: noin 2 000 syöte- ja
4 000 tulostetokenia tekstiä kohti hinnoilla $0,10/$0,50 (Haiku 5.5) ja $2/$10 (Sonnet 5.5) miljoonalta.

| Ajo | Haiku 5.5 | Sonnet 5.5 |
|---|---|---|
| Koe-erä, 6 tekstiä | noin 0,01 $ | noin 0,26 $ |
| Kaikki 63 tekstiä | noin 0,14 $ | noin 2,80 $ |

Pahimmillaan (kaikki kolme yritystä käytetään) summat kolminkertaistuvat.

**Files:** Create: `corpus/*/tekstit/**`. Modify: `tests/corpus/test_committed_corpus.py`, `DECISIONS.md`, `README.md`, `CLAUDE.md`

- [x] **Step 1: Pyydä omistajalta lupa koe-erään ja varmista API-avain.** Avain ja pääsy osoitteeseen `api.anthropic.com` tarvitaan. Avainta ei liitetä keskusteluun.
- [x] **Step 2: Aja koe-erä molemmilla malleilla** (yksi yritysteksti ja yksi käsin kirjoitettu kohde jokaiselta yritykseltä) kansioihin repon ulkopuolelle (`--out`). Kirjaa ensimmäisellä yrityksellä hyväksytyt, tokenit ja todellinen hinta.
- [x] **Step 3: Omistaja lukee tekstit rinnakkain ja valitsee mallin.** Muista mainita: jos sama malli kirjoittaa aineiston ja vastaa kysymyksiin, tulos voi näyttää liian hyvältä.
  Toteutui 2026-12-26: Haiku 5.5 hyväksyttiin 4/6 (0,03 $) ja Sonnet 5.5 5/6 (0,32 $), kumpikaan
  ei kertaakaan ensimmäisellä yrityksellä. Omistaja valitsi Sonnet 5.5:n. Tarkistus hylkäsi myös
  oikeita ilmauksia, joten se korjattiin ennen koko ajoa, ja hylätyt yritykset tallennetaan.
- [ ] **Step 4: Aja `--dry-run`, kerro toteutuneeseen hintaan perustuva arvio ja aja koko erä luvan jälkeen.**
- [ ] **Step 5: Lisää testit `test_committed_corpus.py`:iin**
  - `test_every_text_exists_is_current_and_passes_fact_check`: `text_problems(job) == []` jokaiselle.
  - `test_no_orphan_texts`: jokaisella tekstillä on YAML-lähde.
- [ ] **Step 6: Omistaja tarkistaa otoksen:** kolme yritystekstiä ja 9 kohdetta. Huomio kellonaikojen merkitykseen (saapuminen, aikaistus, takaraja) ja kieltoihin, koska koodi ei varmista niitä täysin.
- [ ] **Step 7: Päivitä dokumentaatio.** DECISIONS.md: tietomalli ja yhdistämissääntö, aineiston tuotanto ja tarkistus, valittu malli lukuineen. README: aineiston rakenne, komennot ja rajoitukset (numerosanat ja arvojen merkitys lauseessa jäävät ihmisen tarkistettaviksi). CLAUDE.md: nykytila ja komennot.
- [ ] **Step 8:** `make check` → läpi, push, CI vihreä.
- [ ] **Step 9: Commit** `feat: generoidut tekstit` ja `docs: vaihe 2 valmis`

---

## Vaihe on valmis, kun

- 3 yritystä, 60 kohdetta ja 63 tekstiä ovat repossa, ja CI tarkistaa ne joka ajossa.
- YAML:n muutos ilman uutta tekstiä kaataa CI:n.
- Omistaja osaa selittää, miksi teksti hyväksytään tai hylätään ja miten kohteen poikkeus voittaa.
- Vaihetta 3 ei aloiteta kysymättä.
