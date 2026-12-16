# Vaihe 1: runko – toteutussuunnitelma

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Tavoite:** Uusi projektirunko, jossa on lukitut riippuvuudet, CI, PostgreSQL + pgvector
Docker Composella, oma migraatioajuri ja yritysten erottelu rivitason käyttöoikeuksilla
(RLS) testattuna. Vanha koodi poistetaan ja tallennetaan tagiin.

**Arkkitehtuuri:** Python-paketti `src/guest_rag/`. Tietokantaa käytetään psycopg 3:lla
suoralla SQL:llä. Skeema rakennetaan numeroiduista SQL-tiedostoista (`migrations/`), jotka
oma ajuri ajaa. Sovellus yhdistää tietokantaan vähäoikeuksisena `app_user`-roolina, ja
jokainen yrityskohtainen kysely tehdään transaktiossa, johon yritys on asetettu.
FastAPI-sovelluksessa on vain `/health`-reitti.

**Teknologiat:** Python 3.12, uv, psycopg 3, PostgreSQL 16 + pgvector
(`pgvector/pgvector:pg16`), FastAPI, uvicorn, pytest, pytest-cov, ruff, mypy, GitHub Actions,
Dependabot.

**Suunnitelma (spec):** `docs/superpowers/specs/2026-12-09-rag-alusta-design.md`.
Lue myös `CLAUDE.md` ja `projektiohjeet.md`.

## Omistajan päätökset tähän vaiheeseen (2026-12-16)

- Tietokanta: psycopg 3 ja SQL suoraan. Migraatiot SQL-tiedostoina ja omalla ajurilla.
- Vanha koodi poistetaan. Viimeinen versio tallennetaan git-tagiin `legacy-v0`.

- Toteutustapa: Native (superpowers:executing-plans). Aliagentteja käytetään tarvittaessa, esimerkiksi tehtävän 4 (RLS) tarkistukseen.

## Toteuttajan pienet päätökset

- Python 3.12, riippuvuudet uv:llä (`pyproject.toml` + `uv.lock`), paketin nimi `guest_rag`, src-rakenne.
- DECISIONS.md ja README englanniksi (arvioijat lukevat niitä); CLAUDE.md suomeksi.
- Testit ajetaan erillistä tietokantapalvelua `db-test` (portti 5433) vasten, koska
  Postgres-roolit ovat koko palvelimen yhteisiä ja testit asettavat `app_user`-roolin salasanan.
- Yhteyspooli jätetään pois tästä vaiheesta: `/health` avaa yhden yhteyden per kutsu.

## Globaalit rajoitteet

- Koodi, tunnisteet, DECISIONS.md ja README englanniksi. Aineisto ja demo suomeksi.
- Ei API-kutsuja testeissä. Ei salaisuuksia koodiin, lokeihin tai committeihin; `.env` gitignoressa, `.env.example` repossa.
- Sovelluksen tietokantakäyttäjä ei omista tauluja, ei ole pääkäyttäjä eikä ohita RLS:ää.
- RLS käytössä (`ENABLE` ja `FORCE`) jokaisessa taulussa, jossa on sarake `company_id`, sekä taulussa `companies`.
- Yritys asetetaan jokaiseen transaktioon transaktion ajaksi (`set_config(..., true)`, eli sama kuin `SET LOCAL`).
- Skeemamuutokset vain migraatioina.
- CI epäonnistuu, jos mikä tahansa vaihe epäonnistuu. Varoituksia ei ohiteta.
- Paikallinen tarkistus yhdellä komennolla: `make check`.
- Commit-viestit Conventional Commits -etuliitteillä, suomeksi.

## Tarkistuksen painopisteet (Review Focus)

1. **Yhteys käytetään uudelleen yrityksen asettamisen jälkeen.** Kun transaktio on päättynyt,
   Postgres palauttaa asetukselle tyhjän merkkijonon eikä NULLia. Kyselyn ilman yritystä pitää
   palauttaa nolla riviä, ei virhettä eikä edellisen yrityksen rivejä. Samasta syystä
   yrityskohtaista transaktiota ei saa avata jo käynnissä olevan transaktion sisään, koska
   asetus jäisi voimaan ulomman transaktion loppuun asti. (Tehtävä 4)
2. **Kysely tai lisäys ilman asetettua yritystä.** SELECT palauttaa nolla riviä, INSERT hylätään. (Tehtävä 4)
3. **Migraatio epäonnistuu kesken.** Epäonnistunut migraatio perutaan kokonaan eikä sitä
   merkitä ajetuksi; korjattu migraatio voidaan ajaa uudelleen. (Tehtävä 3)
4. **Migraatiot ajetaan kahdesti tai kahdesta prosessista yhtä aikaa.** Toinen ajo ei tee
   mitään eikä kaadu. (Tehtävä 3)
5. **CI:stä puuttuu tietokanta-asetus.** Tietokantatestit epäonnistuvat CI:ssä eivätkä ohitu
   hiljaa. Paikallisesti ne ohitetaan selkeällä syyllä. (Tehtävä 2)

---

## Tiedostorakenne

| Tiedosto | Vastuu |
|---|---|
| `pyproject.toml`, `uv.lock`, `.python-version` | Riippuvuudet, ruff-, mypy-, pytest- ja coverage-asetukset |
| `Makefile` | `check`, `test`, `lint`, `db-up`, `migrate`, `run` |
| `compose.yaml` | Palvelut `db` (5432, pysyvä volyymi) ja `db-test` (5433, tmpfs) |
| `.env.example` | Kaikki ympäristömuuttujat esimerkkiarvoin |
| `src/guest_rag/config.py` | Ympäristömuuttujien luku ja validointi |
| `src/guest_rag/db/migrate.py` | Migraatioiden löytäminen, ajaminen ja komentorivi |
| `src/guest_rag/db/tenant.py` | Yrityskohtainen transaktio |
| `src/guest_rag/api.py` | FastAPI-sovellus ja `/health` |
| `migrations/001_extensions_and_roles.sql` | pgvector ja `app_user`-rooli |
| `migrations/002_tenancy.sql` | `companies`, `properties`, RLS ja oikeudet |
| `tests/conftest.py` | Testitietokannan luonti ja yhteydet |
| `tests/test_config.py`, `tests/test_migrate.py`, `tests/test_tenancy.py`, `tests/test_api.py` | Testit |
| `.github/workflows/ci.yml`, `.github/dependabot.yml` | CI ja riippuvuuspäivitykset |
| `DECISIONS.md`, `README.md`, `CLAUDE.md` | Dokumentaatio |

---

### Tehtävä 1: Vanhan koodin poisto ja projektirunko

**Files:**
- Delete: `avustaja/`, `tietopohja/`, `eval/`, `tests/` (vanhat), `requirements.txt`
- Create: `pyproject.toml`, `.python-version`, `uv.lock`, `Makefile`, `.env.example`, `src/guest_rag/__init__.py`, `src/guest_rag/config.py`, `tests/__init__.py`, `tests/test_config.py`, `DECISIONS.md`
- Modify: `.gitignore`

**Interfaces:**
- Produces:
  - `class ConfigError(Exception)`
  - `@dataclass(frozen=True) class AppSettings: database_url: str`
  - `@dataclass(frozen=True) class MigrationSettings: admin_database_url: str; app_db_password: str`
  - `load_app_settings(env: Mapping[str, str]) -> AppSettings` (lukee `DATABASE_URL`)
  - `load_migration_settings(env: Mapping[str, str]) -> MigrationSettings` (lukee `ADMIN_DATABASE_URL`, `APP_DB_PASSWORD`)

- [ ] **Step 1: Tagaa vanha versio ja pushaa tagi**

```bash
git tag -a legacy-v0 359335e -m "Viimeinen versio vanhasta yhden yrityksen avustajasta"
git push origin legacy-v0
```

Expected: `git ls-remote --tags origin` näyttää `refs/tags/legacy-v0`.

- [ ] **Step 2: Poista vanha koodi**

`git rm -r avustaja tietopohja eval tests requirements.txt`. Älä poista `projektiohjeet.md`:tä, `docs/`-kansiota, `CLAUDE.md`:tä eikä `README.md`:tä (README kirjoitetaan uudelleen tehtävässä 6).

- [ ] **Step 3: Luo uv-projekti**

`uv init --package --name guest-rag --python 3.12` ja siivoa generoitu esimerkkikoodi pois.
Riippuvuudet: `uv add psycopg[binary] fastapi uvicorn[standard]` ja
`uv add --dev pytest pytest-cov ruff mypy httpx`.
`pyproject.toml`:iin:
- ruff: `line-length = 100`, säännöt `E, F, W, I, B, UP, SIM, RUF`
- mypy: `strict = true`, `files = ["src", "tests"]`
- pytest: `testpaths = ["tests"]`, `addopts = "-ra --strict-markers"`, marker `db: requires PostgreSQL`
- coverage: `source = ["guest_rag"]`, `branch = true`

- [ ] **Step 4: Päivitä `.gitignore` ja luo `.env.example`**

`.gitignore`: `.venv/ __pycache__/ .env .coverage htmlcov/ .pytest_cache/ .mypy_cache/ .ruff_cache/ data/`.
`.env.example`:

```
POSTGRES_PASSWORD=change-me
APP_DB_PASSWORD=change-me-too
ADMIN_DATABASE_URL=postgresql://postgres:change-me@localhost:5432/guest_rag
DATABASE_URL=postgresql://app_user:change-me-too@localhost:5432/guest_rag
TEST_ADMIN_DATABASE_URL=postgresql://postgres:postgres@localhost:5433/postgres
```

- [ ] **Step 5: Kirjoita epäonnistuvat testit `tests/test_config.py`**

```python
def test_load_app_settings_reads_database_url() -> None:
    s = load_app_settings({"DATABASE_URL": "postgresql://app_user:x@h/db"})
    assert s.database_url == "postgresql://app_user:x@h/db"

def test_missing_variables_are_all_named() -> None:
    with pytest.raises(ConfigError) as e:
        load_migration_settings({})
    assert "ADMIN_DATABASE_URL" in str(e.value) and "APP_DB_PASSWORD" in str(e.value)

def test_empty_value_counts_as_missing() -> None:
    with pytest.raises(ConfigError, match="DATABASE_URL"):
        load_app_settings({"DATABASE_URL": "  "})

def test_error_message_never_contains_values() -> None:
    with pytest.raises(ConfigError) as e:
        load_migration_settings({"ADMIN_DATABASE_URL": "postgresql://postgres:s3cret@h/db"})
    assert "s3cret" not in str(e.value)
```

- [ ] **Step 6: Aja testit ja varmista, että ne epäonnistuvat**

Run: `uv run pytest tests/test_config.py -v`
Expected: FAIL (`ImportError`).

- [ ] **Step 7: Toteuta `src/guest_rag/config.py`**

Funktiot ottavat ympäristön parametrina (testattavuus); kutsujat antavat `os.environ`.
Virheviesti luettelee puuttuvat nimet, ei koskaan arvoja.

- [ ] **Step 8: Luo `Makefile`**

Kohteet: `lint` (`uv run ruff check .` ja `uv run ruff format --check .`), `typecheck`
(`uv run mypy`), `test` (`uv run pytest --cov --cov-report=term-missing`),
`check: lint typecheck test`. Muut kohteet lisätään myöhemmissä tehtävissä.

- [ ] **Step 9: Luo `DECISIONS.md`**

Muoto `projektiohjeet.md`:n kohdan 4 mukaan, englanniksi. Ensimmäiset merkinnät:
1. `2026-12-09: Multi-tenant RAG platform design` – viittaus speciin ja sen päätöstaulukkoon (ei kopiota).
2. `2026-12-16: Database access with psycopg and plain SQL, own migration runner` – vaihtoehdot a/b/c (psycopg + SQL, SQLAlchemy Core + Alembic, SQLAlchemy ORM + Alembic), päätti omistaja, perustelu: vähän tauluja, RLS ja haku ovat joka tapauksessa SQL:ää, jokainen kysely näkyvissä.
3. `2026-12-16: Legacy single-tenant code removed, preserved as tag legacy-v0` – vaihtoehdot (poisto + tagi, legacy-kansio, rinnakkain), päätti omistaja.
4. `2026-12-16: Embedding model bge-m3` – upotusmallien vertailutaulukko vanhasta README:stä (multilingual-e5-small/base/large ja bge-m3, hit@1, hit@4, MRR) ja maininta, että se mitattiin vanhalla tietopohjalla (`legacy-v0`).
5. `2026-12-16: Vector index HNSW, compared against brute force and IVFFlat` – viittaus specin päätökseen.

- [ ] **Step 10: Aja `make check`**

Expected: lint ja mypy puhtaita, 4 testiä läpi.

- [ ] **Step 11: Commit**

```bash
git add -A
git commit -m "chore: vanha koodi pois, uusi projektirunko uv:llä"
```

---

### Tehtävä 2: Docker Compose ja testitietokanta

**Files:**
- Create: `compose.yaml`, `tests/conftest.py`, `tests/test_database_fixture.py`
- Modify: `Makefile`

**Interfaces:**
- Produces (`tests/conftest.py`):
  - `@dataclass(frozen=True) class TestDatabase: name: str; admin_url: str; app_url: str` – `admin_url` osoittaa tähän tietokantaan pääkäyttäjänä, `app_url` samaan tietokantaan `app_user`-roolina
  - `TEST_APP_PASSWORD = "test-app-password"`
  - `create_database(server_admin_url: str, name: str) -> TestDatabase` – pudottaa ja luo tietokannan
  - fixture `server_admin_url: str` (session): `TEST_ADMIN_DATABASE_URL`
  - fixture `scratch_database: TestDatabase` (session): tyhjä tietokanta `guest_rag_test_scratch` migraatioajurin testeille
  - fixture `scratch_conn: psycopg.Connection[tuple[Any, ...]]` (function): pääkäyttäjäyhteys `scratch_database`-kantaan, autocommit; skeema `public` pudotetaan ja luodaan uudelleen ennen jokaista testiä

- [ ] **Step 1: Luo `compose.yaml`**

Palvelut `db` (image `pgvector/pgvector:pg16`, portti 5432, volyymi `pgdata`, salasana
`${POSTGRES_PASSWORD}`, tietokanta `guest_rag`) ja `db-test` (sama image, portti 5433, `tmpfs:
/var/lib/postgresql/data`, salasana `postgres`). Molemmille healthcheck `pg_isready -U postgres`.

- [ ] **Step 2: Lisää Makefile-kohteet**

`db-up: docker compose up -d --wait db db-test`, `db-down: docker compose down`.

- [ ] **Step 3: Kirjoita fixturet `tests/conftest.py`**

- `server_admin_url`: jos `TEST_ADMIN_DATABASE_URL` puuttuu: kun `CI`-muuttuja on asetettu → `pytest.fail("TEST_ADMIN_DATABASE_URL is required in CI")`, muuten `pytest.skip("set TEST_ADMIN_DATABASE_URL or run make db-up")`.
- `create_database`: `DROP DATABASE IF EXISTS ... WITH (FORCE)` ja `CREATE DATABASE` (nimi `psycopg.sql.Identifier`-arvona). URL:t muodostetaan `psycopg.conninfo.make_conninfo(server_admin_url, dbname=name)` ja `make_conninfo(..., user="app_user", password=TEST_APP_PASSWORD)`.
- Session-fixturet pudottavat tietokantansa session lopussa.
- Kaikki tietokantaa käyttävät testit merkitään `@pytest.mark.db`.

- [ ] **Step 4: Kirjoita testi `tests/test_database_fixture.py`**

```python
@pytest.mark.db
def test_scratch_database_is_reachable(scratch_conn) -> None:
    assert scratch_conn.execute("SELECT current_database()").fetchone() == ("guest_rag_test_scratch",)

@pytest.mark.db
def test_pgvector_is_available(scratch_conn) -> None:
    row = scratch_conn.execute(
        "SELECT 1 FROM pg_available_extensions WHERE name = 'vector'").fetchone()
    assert row == (1,)
```

- [ ] **Step 5: Aja testit tietokannan kanssa ja ilman**

Run: `make db-up && TEST_ADMIN_DATABASE_URL=postgresql://postgres:postgres@localhost:5433/postgres uv run pytest tests/test_database_fixture.py -v`
Expected: 2 passed.
Run: `uv run pytest tests/test_database_fixture.py -v` (ilman muuttujaa)
Expected: 2 skipped, syynä `set TEST_ADMIN_DATABASE_URL or run make db-up`.
Run: `CI=true uv run pytest tests/test_database_fixture.py`
Expected: virhe `TEST_ADMIN_DATABASE_URL is required in CI`.

- [ ] **Step 6: Commit**

```bash
git add compose.yaml Makefile tests/
git commit -m "feat: PostgreSQL ja pgvector Docker Composella, testitietokanta"
```

---

### Tehtävä 3: Migraatioajuri

**Files:**
- Create: `src/guest_rag/db/__init__.py`, `src/guest_rag/db/migrate.py`, `tests/test_migrate.py`

**Interfaces:**
- Consumes: fixturet `scratch_database`, `scratch_conn` (tehtävä 2)
- Produces:
  - `class MigrationError(Exception)`
  - `@dataclass(frozen=True) class Migration: version: int; name: str; sql: str`
  - `discover_migrations(directory: Path) -> list[Migration]` – järjestyksessä version mukaan
  - `apply_migrations(conn: psycopg.Connection[Any], migrations: list[Migration]) -> list[int]` – palauttaa tällä kertaa ajetut versiot
  - `MIGRATIONS_DIR: Path` – repon `migrations/`-kansio

- [ ] **Step 1: Kirjoita epäonnistuvat yksikkötestit (ei tietokantaa)**

```python
def test_discover_sorts_by_version(tmp_path: Path) -> None:
    (tmp_path / "002_b.sql").write_text("SELECT 2;")
    (tmp_path / "001_a.sql").write_text("SELECT 1;")
    assert [m.version for m in discover_migrations(tmp_path)] == [1, 2]
    assert discover_migrations(tmp_path)[0].name == "a"

def test_discover_rejects_bad_file_name(tmp_path: Path) -> None:
    (tmp_path / "1-initial.sql").write_text("SELECT 1;")
    with pytest.raises(MigrationError, match="1-initial.sql"):
        discover_migrations(tmp_path)

def test_discover_rejects_duplicate_version(tmp_path: Path) -> None:
    (tmp_path / "001_a.sql").write_text("SELECT 1;")
    (tmp_path / "001_b.sql").write_text("SELECT 1;")
    with pytest.raises(MigrationError, match="001"):
        discover_migrations(tmp_path)

def test_discover_ignores_non_sql_files(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text("x")
    assert discover_migrations(tmp_path) == []
```

Hyväksytty tiedostonimi: `^(\d{3})_([a-z0-9_]+)\.sql$`.

- [ ] **Step 2: Aja testit ja varmista, että ne epäonnistuvat**

Run: `uv run pytest tests/test_migrate.py -v`
Expected: FAIL (`ImportError`).

- [ ] **Step 3: Toteuta `Migration`, `MigrationError` ja `discover_migrations`**

- [ ] **Step 4: Aja yksikkötestit**

Expected: 4 passed.

- [ ] **Step 5: Kirjoita epäonnistuvat integraatiotestit (`@pytest.mark.db`)**

```python
def test_apply_runs_pending_and_records_them(scratch_conn) -> None:
    ms = [Migration(1, "t", "CREATE TABLE t1 (id int);")]
    assert apply_migrations(scratch_conn, ms) == [1]
    assert scratch_conn.execute("SELECT version, name FROM schema_migrations").fetchall() == [(1, "t")]

def test_apply_twice_is_noop(scratch_conn) -> None:
    ms = [Migration(1, "t", "CREATE TABLE t1 (id int);")]
    apply_migrations(scratch_conn, ms)
    assert apply_migrations(scratch_conn, ms) == []

def test_failed_migration_is_rolled_back_and_not_recorded(scratch_conn) -> None:
    bad = [Migration(1, "ok", "CREATE TABLE t1 (id int);"),
           Migration(2, "bad", "CREATE TABLE t2 (id int); SELECT * FROM missing_table;")]
    with pytest.raises(MigrationError, match="002_bad"):
        apply_migrations(scratch_conn, bad)
    assert scratch_conn.execute("SELECT version FROM schema_migrations").fetchall() == [(1,)]
    assert scratch_conn.execute("SELECT to_regclass('t2')").fetchone() == (None,)
    fixed = [bad[0], Migration(2, "bad", "CREATE TABLE t2 (id int);")]
    assert apply_migrations(scratch_conn, fixed) == [2]

def test_concurrent_runs_apply_each_migration_once(scratch_database, scratch_conn) -> None:
    # kaksi säiettä, kummallakin oma yhteys; tulosten yhdiste == [1] ja schema_migrationsissa yksi rivi
    ...
```

`scratch_conn` antaa jokaiselle testille puhtaan skeeman. Rinnakkaistesti avaa kaksi omaa
yhteyttä osoitteeseen `scratch_database.admin_url`; sen runko on toteuttajan, mutta tarkistukset
ovat yllä kommentissa.

- [ ] **Step 6: Aja ja varmista epäonnistuminen**

Expected: FAIL (`apply_migrations` puuttuu).

- [ ] **Step 7: Toteuta `apply_migrations`**

- Luo `schema_migrations (version int PRIMARY KEY, name text NOT NULL, applied_at timestamptz NOT NULL DEFAULT now())`, jos sitä ei ole.
- Jokainen migraatio omassa transaktiossaan: ota ensin `pg_advisory_xact_lock(<vakio>)`, tarkista onko versio jo ajettu, aja SQL, lisää rivi. Lukko vapautuu transaktion lopussa, ja toinen prosessi näkee lukon jälkeen rivin ja ohittaa version.
- psycopg-virhe kääritään `MigrationError`-poikkeukseksi, jonka viestissä on `f"{version:03d}_{name}"` ja Postgresin virheteksti.

- [ ] **Step 8: Aja kaikki migraatiotestit**

Run: `TEST_ADMIN_DATABASE_URL=... uv run pytest tests/test_migrate.py -v`
Expected: 8 passed.

- [ ] **Step 9: Commit**

```bash
git add src/guest_rag/db tests/test_migrate.py
git commit -m "feat: oma migraatioajuri SQL-tiedostoille"
```

DECISIONS.md:n merkintään 2 lisätään yksi rivi lukon käytöstä, jos toteutus poikkeaa yllä kuvatusta.

---

### Tehtävä 4: Skeema, roolit ja yritysten erottelu (RLS)

**Files:**
- Create: `migrations/001_extensions_and_roles.sql`, `migrations/002_tenancy.sql`, `src/guest_rag/db/tenant.py`, `tests/test_tenancy.py`
- Modify: `src/guest_rag/db/migrate.py` (`set_app_password`, komentorivi), `tests/conftest.py`, `Makefile` (kohde `migrate`), `DECISIONS.md`

**Interfaces:**
- Consumes: `apply_migrations`, `discover_migrations`, `MIGRATIONS_DIR`, `MigrationError` (tehtävä 3); `load_migration_settings`, `ConfigError` (tehtävä 1); `create_database`, `TestDatabase`, `TEST_APP_PASSWORD`, `server_admin_url` (tehtävä 2)
- Produces:
  - taulut `companies (id bigint identity PK, name text NOT NULL UNIQUE)` ja `properties (id bigint identity PK, company_id bigint NOT NULL REFERENCES companies, name text NOT NULL)`
  - rooli `app_user` (LOGIN, ei SUPERUSER, ei BYPASSRLS, ei omista tauluja)
  - `tenant_transaction(conn: psycopg.Connection[Any], company_id: int) -> Iterator[psycopg.Connection[Any]]` (contextmanager; vaatii, ettei yhteydellä ole käynnissä transaktiota)
  - `set_app_password(conn: psycopg.Connection[Any], password: str) -> None`
  - komentorivi `python -m guest_rag.db.migrate`
  - fixturet (`tests/conftest.py`):
    - `migrated_database: TestDatabase` (session): tietokanta `guest_rag_test`, migraatiot ajettu, `set_app_password(TEST_APP_PASSWORD)`, yritykset "Company A" ja "Company B" sekä kohteet "Property A1" ja "Property B1" lisätty pääkäyttäjänä
    - `company_ids: CompanyIds` (session): `@dataclass(frozen=True) class CompanyIds: a: int; b: int`
    - `migrated_admin_conn` (function): pääkäyttäjäyhteys `migrated_database`-kantaan, autocommit
    - `app_conn` (function): yhteys `migrated_database.app_url`-osoitteeseen, `autocommit=True`

- [ ] **Step 1: Kirjoita epäonnistuvat testit `tests/test_tenancy.py` (`@pytest.mark.db`)**

```python
def test_company_sees_only_own_properties(app_conn, company_ids) -> None:
    with tenant_transaction(app_conn, company_ids.a) as c:
        names = [r[0] for r in c.execute("SELECT name FROM properties")]
    assert names == ["Property A1"]

def test_no_company_set_returns_no_rows(app_conn) -> None:
    assert app_conn.execute("SELECT count(*) FROM properties").fetchone() == (0,)

def test_reused_connection_does_not_leak_previous_company(app_conn, company_ids) -> None:
    with tenant_transaction(app_conn, company_ids.a) as c:
        c.execute("SELECT 1")
    assert app_conn.execute("SELECT count(*) FROM properties").fetchone() == (0,)

def test_cannot_insert_for_other_company(app_conn, company_ids) -> None:
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        with tenant_transaction(app_conn, company_ids.a) as c:
            c.execute("INSERT INTO properties (company_id, name) VALUES (%s, 'x')", (company_ids.b,))

def test_cannot_insert_without_company(app_conn, company_ids) -> None:
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        app_conn.execute("INSERT INTO properties (company_id, name) VALUES (%s, 'x')", (company_ids.a,))

def test_cannot_update_rows_into_other_company(app_conn, company_ids) -> None:
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        with tenant_transaction(app_conn, company_ids.a) as c:
            c.execute("UPDATE properties SET company_id = %s", (company_ids.b,))

def test_companies_table_shows_only_own_company(app_conn, company_ids) -> None:
    with tenant_transaction(app_conn, company_ids.b) as c:
        assert c.execute("SELECT id FROM companies").fetchall() == [(company_ids.b,)]

def test_app_user_cannot_bypass_rls(migrated_admin_conn) -> None:
    row = migrated_admin_conn.execute(
        "SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = 'app_user'").fetchone()
    assert row == (False, False)
    owners = migrated_admin_conn.execute(
        "SELECT count(*) FROM pg_tables WHERE schemaname='public' AND tableowner='app_user'").fetchone()
    assert owners == (0,)

def test_every_tenant_table_has_forced_rls(migrated_admin_conn) -> None:
    # vartiotesti: kaikki public-skeeman taulut, joissa on sarake company_id, sekä companies
    rows = migrated_admin_conn.execute("""
        SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity
        FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public' AND c.relkind = 'r'
          AND (c.relname = 'companies' OR EXISTS (
              SELECT 1 FROM pg_attribute a WHERE a.attrelid = c.oid AND a.attname = 'company_id'))
    """).fetchall()
    assert {r[0] for r in rows} >= {"companies", "properties"}
    assert all(r[1] and r[2] for r in rows), rows

def test_app_password_with_quotes_works(migrated_admin_conn, migrated_database) -> None:
    set_app_password(migrated_admin_conn, "it's \"tricky\"")
    url = psycopg.conninfo.make_conninfo(migrated_database.app_url, password="it's \"tricky\"")
    with psycopg.connect(url) as c:
        assert c.execute("SELECT current_user").fetchone() == ("app_user",)
    set_app_password(migrated_admin_conn, TEST_APP_PASSWORD)

def test_tenant_transaction_refuses_to_nest(app_conn, company_ids) -> None:
    with app_conn.transaction(), pytest.raises(RuntimeError):
        with tenant_transaction(app_conn, company_ids.a):
            pass
```


- [ ] **Step 2: Aja ja varmista epäonnistuminen**

Expected: FAIL (migraatiot ja `tenant_transaction` puuttuvat).

- [ ] **Step 3: Kirjoita `migrations/001_extensions_and_roles.sql`**

`CREATE EXTENSION IF NOT EXISTS vector;` ja `DO`-lohko, joka luo roolin
`app_user NOLOGIN NOSUPERUSER NOBYPASSRLS`, jos sitä ei ole. Salasana ja LOGIN asetetaan
`set_app_password`-funktiolla, koska SQL-tiedosto ei voi lukea ympäristömuuttujia.

- [ ] **Step 4: Kirjoita `migrations/002_tenancy.sql`**

Taulut yllä. Kummallekin `ENABLE ROW LEVEL SECURITY` ja `FORCE ROW LEVEL SECURITY`.
Käytännöt (sama ehto `USING` ja `WITH CHECK`):

```sql
-- current_setting palauttaa '' (ei NULL) transaktion päätyttyä samassa yhteydessä,
-- joten NULLIF estää virheen ''::bigint ja tekee vertailusta NULLin (ei rivejä).
CREATE POLICY company_isolation ON properties
    USING (company_id = NULLIF(current_setting('app.company_id', true), '')::bigint)
    WITH CHECK (company_id = NULLIF(current_setting('app.company_id', true), '')::bigint);
```

`companies`-taulun käytäntö vertaa saraketta `id`. Oikeudet: `GRANT USAGE ON SCHEMA public`,
`GRANT SELECT, INSERT, UPDATE, DELETE` molempiin tauluihin ja `USAGE` sekvensseihin roolille `app_user`.

- [ ] **Step 5: Toteuta `set_app_password` ja `tenant_transaction`**

`set_app_password`: `ALTER ROLE app_user WITH LOGIN PASSWORD {}` muodostettuna
`psycopg.sql.Literal`-arvolla (utility-lauseet eivät tue parametreja). Salasanaa ei lokiteta.
`tenant_transaction`: jos `conn.info.transaction_status` ei ole `psycopg.pq.TransactionStatus.IDLE`,
nostaa `RuntimeError` (sisäkkäinen transaktio olisi vain savepoint, ja asetus jäisi voimaan
ulomman transaktion loppuun). Muuten avaa `conn.transaction()`, ajaa
`SELECT set_config('app.company_id', %s, true)` parametrilla `str(company_id)` ja yieldaa yhteyden.

- [ ] **Step 6: Aja erottelutestit**

Run: `TEST_ADMIN_DATABASE_URL=... uv run pytest tests/test_tenancy.py -v`
Expected: 11 passed.

- [ ] **Step 7: Komentorivi ja Makefile**

`python -m guest_rag.db.migrate`: lukee `load_migration_settings(os.environ)`, ajaa
`apply_migrations(conn, discover_migrations(MIGRATIONS_DIR))` ja `set_app_password`, tulostaa
ajetut versiot (`Applied: 001_extensions_and_roles, 002_tenancy` tai `Up to date`).
`ConfigError` ja `MigrationError` → viesti stderriin ja paluuarvo 1, ei tracebackia.
Makefile: `migrate: uv run --env-file .env python -m guest_rag.db.migrate`.
Tarkistus: `cp .env.example .env`, `make db-up` (Compose lukee `POSTGRES_PASSWORD`:n
`.env`-tiedostosta, joten se vastaa `ADMIN_DATABASE_URL`:ia) ja `make migrate` kahdesti. Expected: ensin `Applied: ...`, sitten `Up to date`.

- [ ] **Step 8: Kirjaa DECISIONS.md:hen**

`2026-12-16: Tenant isolation with Postgres RLS` – roolit (migraatiot pääkäyttäjänä,
sovellus `app_user`-roolina), `FORCE`, transaktiokohtainen `set_config` ja NULLIF-yksityiskohta,
vartiotesti uusille tauluille.

- [ ] **Step 9: Aja `make check` ja commit**

```bash
git add migrations src/guest_rag/db tests Makefile DECISIONS.md
git commit -m "feat: yritysten erottelu RLS:llä, perusskeema ja roolit"
```

---

### Tehtävä 5: FastAPI-sovellus ja `/health`

**Files:**
- Create: `src/guest_rag/api.py`, `tests/test_api.py`
- Modify: `Makefile` (kohde `run`)

**Interfaces:**
- Consumes: `AppSettings`, `load_app_settings` (tehtävä 1); fixture `migrated_database` (tehtävä 4)
- Produces: `create_app(settings: AppSettings) -> FastAPI`; reitti `GET /health`

- [ ] **Step 1: Kirjoita epäonnistuvat testit**

```python
@pytest.mark.db
def test_health_ok_when_database_reachable(migrated_database) -> None:
    client = TestClient(create_app(AppSettings(database_url=migrated_database.app_url)))
    r = client.get("/health")
    assert r.status_code == 200 and r.json() == {"status": "ok", "database": "ok"}

def test_health_reports_unavailable_database() -> None:
    app = create_app(AppSettings(database_url="postgresql://app_user:x@127.0.0.1:1/none"))
    r = TestClient(app).get("/health")
    assert r.status_code == 503
    assert r.json() == {"status": "degraded", "database": "unavailable"}
    assert "x@" not in r.text
```

- [ ] **Step 2: Aja ja varmista epäonnistuminen**

- [ ] **Step 3: Toteuta `create_app`**

`/health` avaa yhteyden (`connect_timeout=2`), ajaa `SELECT 1`. `psycopg.OperationalError`
→ 503 ja tekninen syy lokiin ilman yhteysosoitetta. Moduulitasolla ei luoda sovellusta eikä
lueta ympäristöä; uvicorn käynnistetään tehdasfunktiolla
(`uvicorn guest_rag.api:app_from_env --factory`, jossa `app_from_env() -> FastAPI` kutsuu `load_app_settings(os.environ)`).

- [ ] **Step 4: Aja testit**

Expected: 2 passed.

- [ ] **Step 5: Makefile ja commit**

`run: uv run --env-file .env uvicorn guest_rag.api:app_from_env --factory --reload`

```bash
git add src/guest_rag/api.py tests/test_api.py Makefile
git commit -m "feat: FastAPI-sovellus ja health-reitti"
```

---

### Tehtävä 6: CI, Dependabot ja dokumentaatio

**Files:**
- Create: `.github/workflows/ci.yml`, `.github/dependabot.yml`
- Modify: `README.md` (kirjoitetaan uudelleen englanniksi), `CLAUDE.md` (osiot 2, 3 ja 8)

- [ ] **Step 1: Kirjoita `.github/workflows/ci.yml`**

Laukaisu: `push` ja `pull_request`. Yksi job `check` (ubuntu-latest):
- service `postgres`: image `pgvector/pgvector:pg16`, `POSTGRES_PASSWORD: postgres`, portti `5433:5432`, health-cmd `pg_isready -U postgres`
- env: `TEST_ADMIN_DATABASE_URL: postgresql://postgres:postgres@localhost:5433/postgres`
- vaiheet: `actions/checkout`, `astral-sh/setup-uv` (välimuisti päällä), `uv sync --locked`,
  `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy`,
  `uv run pytest --cov --cov-report=term-missing --cov-report=xml`
- `CI` on GitHub Actionsissa aina asetettu, joten tietokantatestit epäonnistuvat eivätkä ohitu, jos yhteys puuttuu.

- [ ] **Step 2: Kirjoita `.github/dependabot.yml`**

Kolme kohdetta, viikoittain, pienet päivitykset ryhmiteltyinä (`groups`, `update-types: [minor, patch]`):
`uv` (`/`), `github-actions` (`/`), `docker-compose` (`/`).

- [ ] **Step 3: Pushaa ja varmista CI**

Run: `git push` ja seuraa ajoa: `gh api repos/Lylled/automaticanswer/actions/runs?branch=<haara>&per_page=1`
Expected: `conclusion: success`. Tarkista lokista, että tietokantatestit ajettiin (ei `skipped`).
Jos Dependabot hylkää `docker-compose`-ekosysteemin (näkyy repon Insights → Dependency graph → Dependabot), poista se ja kirjaa syy.

- [ ] **Step 4: Kirjoita README.md uudelleen (englanniksi)**

Vain se, mitä koodi tekee nyt (`projektiohjeet.md`, kohta 10):
- CI-badge
- yhden virkkeen kuvaus ja tila: vaihe 1/8 valmis, linkki speciin (suomeksi) ja DECISIONS.md:hen
- vaatimukset: Docker, uv
- asennus: `cp .env.example .env`, `uv sync`, `make db-up`, `make migrate`, `make run`, `curl localhost:8000/health`
- tarkistukset: `make check` (vaatii `make db-up`)
- arkkitehtuuri lyhyesti: paketti, migraatiot, roolit ja RLS
- tunnetut rajoitukset: ei vielä hakua, aineistoa eikä käyttöliittymää; vanha versio tagissa `legacy-v0`

- [ ] **Step 5: Päivitä CLAUDE.md**

Osio 2: vaihe 1 valmis, seuraavaksi vaiheen 2 suunnitelma. Osio 3: lyhennetään muutamaan riviin
(mitä vanhasta otetaan myöhemmin ja että se löytyy tagista `legacy-v0`). Osio 8: uudet komennot.

- [ ] **Step 6: Suosittele branch protectionia**

Kerro omistajalle: GitHubissa Settings → Branches → sääntö mainille, vaadittu status check `check`.
Tätä ei voi tehdä tästä ympäristöstä.

- [ ] **Step 7: Aja `make check` ja commit**

```bash
git add .github README.md CLAUDE.md
git commit -m "ci: GitHub Actions ja Dependabot, README ja CLAUDE.md vaiheen 1 mukaisiksi"
git push
```

---

## Valmiin määritelmä (vaihe 1)

- `make check` menee läpi paikallisesti, ja CI on vihreä niin, että tietokantatestit ajetaan.
- `make db-up && make migrate && make run` käynnistää sovelluksen, ja `/health` vastaa `{"status": "ok", "database": "ok"}`.
- Tagi `legacy-v0` on GitHubissa, eikä vanhaa koodia ole mainissa.
- DECISIONS.md, README ja CLAUDE.md vastaavat koodia.
- Omistajalle kerrotaan, mitä tehtiin, mitä testattiin ja mitä jäi testaamatta.
