from pathlib import Path
from typing import Any

import pytest

from guest_rag.corpus import properties
from guest_rag.corpus.loader import CorpusError, load_company
from guest_rag.corpus.models import Company, CompanyType, Origin, Property, Topic
from guest_rag.corpus.properties import generate_properties, main, write_properties

RULES: dict[str, Any] = {
    "saapuminen": {"alkaen": "16:00", "takaraja": False, "aikainen_mahdollinen": False},
    "lahto": {"viimeistaan": "11:00", "myohainen_mahdollinen": False},
    "avaimet": {"tapa": "koodilukko"},
    "lemmikit": {"sallittu": False},
    "lisavieraat": {"sallittu": False},
    "lapset": {"vauvansanky": True, "syottotuoli": True},
    "vuoteet": {"erotettavissa": False},
    "liinavaatteet": {
        "lakanat_sisaltyy": True,
        "pyyhkeet_sisaltyy": True,
        "hajusteeton_pesu": False,
    },
    "loppusiivous": {"tapa": "sisaltyy", "lahtotehtavat": ["astiat"]},
    "jatteet": {"paikka": "jatekatos"},
    "pysakointi": {"paikkoja": 0},
    "sauna": {"tyyppi": "ei"},
    "hiljaisuus": {"alkaa": "22:00", "paattyy": "07:00"},
    "peruutus": {"maksuton_viimeistaan_vrk": 14, "myohainen_veloitus_prosentti": 50},
    "internet": {"saatavilla": False},
    "televisio": {"tyyppi": "ei"},
    "varusteet": {"silitysrauta": False, "hiustenkuivaaja": True},
    "polttopuut": {"sisaltyy": True},
    "vene": {"kaytettavissa": False},
    "suksisailytys": {"saatavilla": False},
}

COMPANY_YAML = """\
nimi: Testimökit
tyyppi: mokit
kuvaus: Mökkejä.
tyyli: Lämmin.
yhteystiedot: {puhelin: "000 123 4567", sahkoposti: info@testi.example}
saannot:
  lemmikit: {sallittu: false}
  jatteet: {paikka: piha}
  televisio: {tyyppi: ei}
  lapset: {vauvansanky: true, syottotuoli: true}
  varusteet: {silitysrauta: true, hiustenkuivaaja: true}
  vene: {kaytettavissa: false}
  polttopuut: {sisaltyy: true}
"""


def make_company(company_type: CompanyType = CompanyType.COTTAGES, slug: str = "testi") -> Company:
    return Company.model_validate(
        {
            "slug": slug,
            "nimi": "Testi",
            "tyyppi": company_type,
            "kuvaus": "Kuvaus.",
            "tyyli": "Tyyli.",
            "yhteystiedot": {"puhelin": "000 123 4567", "sahkoposti": "info@testi.example"},
            "saannot": RULES,
        }
    )


def many_properties() -> list[tuple[Company, Property]]:
    """Enough draws over seeds and company types to hit every topic's rare values."""
    return [
        (company, prop)
        for company in map(make_company, CompanyType)
        for seed in range(30)
        for prop in generate_properties(company, seed, 16, set())
    ]


@pytest.fixture
def company_dir(tmp_path: Path) -> Path:
    directory = tmp_path / "testimokit"
    (directory / "kohteet").mkdir(parents=True)
    (directory / "yritys.yaml").write_text(COMPANY_YAML, encoding="utf-8")
    return directory


def test_same_seed_gives_same_properties() -> None:
    company = make_company()
    assert generate_properties(company, 1, 16, set()) == generate_properties(company, 1, 16, set())


def test_different_seed_gives_different_properties() -> None:
    company = make_company()
    assert generate_properties(company, 1, 16, set()) != generate_properties(company, 2, 16, set())


def test_companies_are_drawn_independently() -> None:
    first = generate_properties(make_company(slug="yksi"), 1, 16, set())
    second = generate_properties(make_company(slug="kaksi"), 1, 16, set())
    assert first != second


def test_every_override_differs_from_company_rule() -> None:
    for company, prop in many_properties():
        common = dict(company.rules.items())
        for topic, rule in prop.rules.items():
            assert rule != common[topic], (prop.slug, topic)


def test_each_property_overrides_three_to_seven_topics() -> None:
    counts = {len(prop.rules.items()) for _, prop in many_properties()}
    assert counts == {3, 4, 5, 6, 7}


def test_every_topic_can_be_overridden() -> None:
    topics = {topic for _, prop in many_properties() for topic, _ in prop.rules.items()}
    assert topics == set(Topic)


def test_only_topics_the_company_has_are_overridden(company_dir: Path) -> None:
    company = load_company(company_dir).company
    allowed = {topic for topic, _ in company.rules.items()}
    for prop in generate_properties(company, 1, 16, set()):
        assert {topic for topic, _ in prop.rules.items()} <= allowed


def test_names_are_unique_and_avoid_taken_names() -> None:
    company = make_company()
    first_name = generate_properties(company, 1, 16, set())[0].name
    names = [p.name for p in generate_properties(company, 1, 16, {first_name.upper()})]
    assert len(set(names)) == 16
    assert first_name not in names


def test_addresses_are_unique_within_a_company() -> None:
    for company in map(make_company, CompanyType):
        for seed in range(30):
            addresses = {p.address for p in generate_properties(company, seed, 16, set())}
            assert len(addresses) == 16


def test_generated_properties_are_marked_as_generated() -> None:
    drawn = generate_properties(make_company(), 1, 16, set())
    assert {p.origin for p in drawn} == {Origin.GENERATED}


def test_too_many_properties_raises() -> None:
    with pytest.raises(CorpusError, match="1000"):
        generate_properties(make_company(), 1, 1000, set())


def test_written_files_load_back_equal(company_dir: Path) -> None:
    drawn = generate_properties(make_company(), 1, 16, set())
    write_properties(company_dir, drawn)
    assert load_company(company_dir).properties == sorted(drawn, key=lambda p: p.slug)


def test_clock_times_are_written_in_quotes(company_dir: Path) -> None:
    prop = generate_properties(make_company(), 1, 1, set())[0]
    quiet = {"hiljaisuus": {"alkaa": "22:00", "paattyy": "07:00"}}
    prop = prop.model_copy(update={"rules": type(prop.rules).model_validate(quiet)})
    write_properties(company_dir, [prop])
    text = (company_dir / "kohteet" / f"{prop.slug}.yaml").read_text(encoding="utf-8")
    assert 'alkaa: "22:00"' in text
    assert 'paattyy: "07:00"' in text


def test_write_never_overwrites_handwritten_file(company_dir: Path) -> None:
    drawn = generate_properties(make_company(), 1, 2, set())
    # The last file is the handwritten one: nothing may be written before the check.
    path = company_dir / "kohteet" / f"{drawn[1].slug}.yaml"
    original = (
        "nimi: Oma\nalkupera: kasin\nosoite: Rantatie\nvieraita_enintaan: 2\n"
        "makuuhuoneita: 1\nkuvaus: Oma.\nsaannot: {}\n"
    )
    path.write_text(original, encoding="utf-8")

    with pytest.raises(CorpusError, match=drawn[1].slug):
        write_properties(company_dir, drawn)

    assert path.read_text(encoding="utf-8") == original
    assert list((company_dir / "kohteet").iterdir()) == [path]


def test_write_removes_generated_files_that_are_no_longer_drawn(company_dir: Path) -> None:
    drawn = generate_properties(make_company(), 1, 2, set())
    write_properties(company_dir, drawn)
    write_properties(company_dir, drawn[:1])
    assert load_company(company_dir).properties == drawn[:1]


def test_main_writes_sixteen_properties_for_each_company(
    company_dir: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(properties, "CORPUS_DIR", company_dir.parent)
    assert main() == 0
    assert len(load_company(company_dir).properties) == 16
    assert "testimokit: 16" in capsys.readouterr().out


def test_main_reports_invalid_corpus(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(properties, "CORPUS_DIR", tmp_path / "missing")
    assert main() == 1
    assert "not found" in capsys.readouterr().err
