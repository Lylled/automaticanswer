from pathlib import Path

import pytest

from guest_rag.corpus.loader import CorpusError, load_company, load_corpus
from guest_rag.corpus.models import CompanyType, Origin, Topic

COMPANY = """\
nimi: {name}
tyyppi: mokit
kuvaus: Mökkejä järven rannalla.
tyyli: Lämmin ja puhutteleva.
yhteystiedot:
  puhelin: "000 123 4567"
  sahkoposti: info@jarvenranta.example
saannot:
  lemmikit:
    sallittu: false
"""

PROPERTY = """\
nimi: {name}
alkupera: kasin
osoite: Rantatie 12, Järvenranta
vieraita_enintaan: 6
makuuhuoneita: 2
kuvaus: Hirsimökki rannalla.
"""


def write_company(root: Path, slug: str = "mokit", name: str = "Järvenranta") -> Path:
    directory = root / slug
    (directory / "kohteet").mkdir(parents=True)
    (directory / "yritys.yaml").write_text(COMPANY.format(name=name), encoding="utf-8")
    return directory


def write_property(
    company: Path, slug: str, name: str | None = None, rules: str = "saannot: {}\n"
) -> None:
    text = PROPERTY.format(name=name or slug.title()) + rules
    (company / "kohteet" / f"{slug}.yaml").write_text(text, encoding="utf-8")


def test_load_company_reads_company_and_properties_sorted_by_slug(tmp_path: Path) -> None:
    directory = write_company(tmp_path)
    write_property(directory, "koivula")
    write_property(directory, "haapala")

    corpus = load_company(directory)

    assert (corpus.company.slug, corpus.company.name) == ("mokit", "Järvenranta")
    assert corpus.company.type is CompanyType.COTTAGES
    assert [topic for topic, _ in corpus.company.rules.items()] == [Topic.PETS]
    assert [p.slug for p in corpus.properties] == ["haapala", "koivula"]
    assert corpus.properties[0].origin is Origin.HANDWRITTEN
    assert corpus.directory == directory


def test_unquoted_time_is_rejected_with_file_and_field(tmp_path: Path) -> None:
    directory = write_company(tmp_path)
    rules = 'saannot:\n  hiljaisuus:\n    alkaa: 22:00\n    paattyy: "07:00"\n'
    write_property(directory, "haapala", rules=rules)
    with pytest.raises(CorpusError) as error:
        load_company(directory)
    for text in ("haapala.yaml", "hiljaisuus.alkaa", "quote the time"):
        assert text in str(error.value)


def test_duplicate_key_is_rejected(tmp_path: Path) -> None:
    directory = write_company(tmp_path)
    rules = (
        "saannot:\n  lemmikit:\n    sallittu: false\n  lemmikit:\n"
        "    sallittu: true\n    maksu_eur_yo: 5\n    enintaan: 1\n"
    )
    write_property(directory, "haapala", rules=rules)
    with pytest.raises(CorpusError, match=r"haapala\.yaml.*'lemmikit'.*line 10"):
        load_company(directory)


@pytest.mark.parametrize(
    "content", [b"nimi: [", b"", b"- a\n- b\n", b"nimi: \xff\n", b"? [a]\n: 1\n"]
)
def test_invalid_yaml_and_empty_file_raise_corpus_error(tmp_path: Path, content: bytes) -> None:
    directory = write_company(tmp_path)
    (directory / "kohteet" / "haapala.yaml").write_bytes(content)
    with pytest.raises(CorpusError, match=r"haapala\.yaml"):
        load_company(directory)


def test_all_invalid_files_are_reported_together(tmp_path: Path) -> None:
    first, second = write_company(tmp_path, "aa", "A"), write_company(tmp_path, "bb", "B")
    for directory, slug in ((first, "haapala"), (first, "koivula"), (second, "mantyla")):
        write_property(directory, slug, rules="")
    with pytest.raises(CorpusError) as error:
        load_corpus(tmp_path)
    for name in ("haapala.yaml", "koivula.yaml", "mantyla.yaml"):
        assert name in str(error.value)


def test_slug_in_yaml_is_rejected(tmp_path: Path) -> None:
    directory = write_company(tmp_path)
    write_property(directory, "haapala", rules="saannot: {}\nslug: koivula\n")
    with pytest.raises(CorpusError, match="slug"):
        load_company(directory)


def test_duplicate_property_name_in_company_is_rejected(tmp_path: Path) -> None:
    directory = write_company(tmp_path)
    write_property(directory, "haapala", name="Haapala")
    write_property(directory, "haapala-2", name="haapala")
    with pytest.raises(CorpusError, match="same name"):
        load_company(directory)


def test_duplicate_company_name_is_rejected(tmp_path: Path) -> None:
    write_company(tmp_path, "aa", "Järvenranta")
    write_company(tmp_path, "bb", "Järvenranta")
    with pytest.raises(CorpusError, match="same name"):
        load_corpus(tmp_path)


def test_bad_slug_is_rejected(tmp_path: Path) -> None:
    directory = write_company(tmp_path)
    write_property(directory, "Iso Mökki")
    with pytest.raises(CorpusError, match=r"Iso Mökki.*a-z"):
        load_company(directory)


def test_missing_company_file_is_rejected(tmp_path: Path) -> None:
    (tmp_path / "mokit").mkdir()
    with pytest.raises(CorpusError, match=r"yritys\.yaml"):
        load_company(tmp_path / "mokit")


def test_missing_corpus_directory_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(CorpusError, match="puuttuu"):
        load_corpus(tmp_path / "puuttuu")


def test_corpus_without_companies_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(CorpusError, match="No companies"):
        load_corpus(tmp_path)


def test_load_corpus_reads_companies_sorted_by_slug(tmp_path: Path) -> None:
    write_company(tmp_path, "bb", "B")
    write_company(tmp_path, "aa", "A")
    assert [c.company.slug for c in load_corpus(tmp_path)] == ["aa", "bb"]
