from pathlib import Path

import pytest

from guest_rag.corpus import texts
from guest_rag.corpus.loader import load_company
from guest_rag.corpus.texts import TextJob, build_jobs, generate, main, text_problems
from guest_rag.corpus.writer import Completion, WriterError

COMPANY = """\
nimi: Testimökit
tyyppi: mokit
kuvaus: Mökkejä.
tyyli: Lämmin ja puhutteleva.
yhteystiedot: {puhelin: "000 123 4567", sahkoposti: info@testi.example}
saannot:
  hiljaisuus: {alkaa: "22:00", paattyy: "07:00"}
"""

PROPERTY = """\
nimi: Haapala
alkupera: kasin
osoite: Haapatie 4, Hopeajärvi
vieraita_enintaan: 6
makuuhuoneita: 2
kuvaus: Hirsimökki.
saannot:
  lemmikit: {sallittu: true, maksu_eur_yo: 15, enintaan: 3}
"""

COMPANY_TEXT = """\
# Testimökit

<!-- aihe: yhteystiedot -->
Soita 000 123 4567 tai kirjoita info@testi.example.

<!-- aihe: hiljaisuus -->
Hiljaisuus alkaa klo 22.00 ja päättyy klo 7.00.
"""

PROPERTY_TEXT = """\
# Haapala

<!-- aihe: perustiedot -->
Osoite on Haapatie 4, Hopeajärvi. Mökissä on 2 makuuhuonetta ja tilaa 6 vieraalle.

<!-- aihe: lemmikit -->
Lemmikit ovat tervetulleita, enintään 3. Maksu on 15 € yöltä.
"""

WITHOUT_FEE = PROPERTY_TEXT.replace(" Maksu on 15 € yöltä.", "")


class FakeWriter:
    """Returns the given answers in order and remembers the prompts."""

    model = "fake-model"

    def __init__(self, *answers: str | WriterError) -> None:
        self.answers = list(answers)
        self.prompts: list[str] = []

    def write(self, system: str, prompt: str) -> Completion:
        self.prompts.append(prompt)
        answer = self.answers.pop(0)
        if isinstance(answer, WriterError):
            raise answer
        return Completion(answer, input_tokens=100, output_tokens=10)


@pytest.fixture
def company_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "corpus"
    directory = root / "testimokit"
    (directory / "kohteet").mkdir(parents=True)
    (directory / "yritys.yaml").write_text(COMPANY, encoding="utf-8")
    (directory / "kohteet" / "haapala.yaml").write_text(PROPERTY, encoding="utf-8")
    monkeypatch.setattr(texts, "CORPUS_DIR", root)
    return directory


def jobs(company_dir: Path) -> tuple[TextJob, TextJob]:
    company, prop = build_jobs(load_company(company_dir), company_dir / "tekstit")
    return company, prop


def run(writer: FakeWriter, *extra: str) -> int:
    return main(["--model", "fake-model", *extra], writer)


def test_valid_text_is_saved_with_header(company_dir: Path) -> None:
    _, job = jobs(company_dir)
    assert text_problems(job) != []

    generate(job, FakeWriter(PROPERTY_TEXT))

    assert job.path == company_dir / "tekstit" / "kohteet" / "haapala.md"
    saved = job.path.read_text(encoding="utf-8")
    header = f"---\nmodel: fake-model\nsource_sha256: {job.source_hash}\n---\n\n"
    assert saved == header + PROPERTY_TEXT
    assert text_problems(job) == []
    assert [path.name for path in job.path.parent.iterdir()] == ["haapala.md"]


def test_invalid_text_is_retried_with_problems_in_prompt(company_dir: Path) -> None:
    _, job = jobs(company_dir)
    writer = FakeWriter(WITHOUT_FEE, PROPERTY_TEXT)

    assert generate(job, writer) == Completion(PROPERTY_TEXT, input_tokens=200, output_tokens=20)

    assert writer.prompts[0] == job.prompt
    assert "lemmikit.maksu_eur_yo" in writer.prompts[1]
    assert WITHOUT_FEE in writer.prompts[1]
    assert text_problems(job) == []


def test_gives_up_after_three_attempts_and_writes_nothing(company_dir: Path) -> None:
    _, job = jobs(company_dir)
    writer = FakeWriter(*[WITHOUT_FEE] * 4)
    with pytest.raises(WriterError, match=r"lemmikit\.maksu_eur_yo"):
        generate(job, writer)
    assert len(writer.prompts) == 3
    assert not job.path.exists()


def test_rejected_attempts_are_saved_with_their_problems(company_dir: Path) -> None:
    _, job = jobs(company_dir)
    rejected = company_dir / "tekstit" / "kohteet" / "haapala.rejected.txt"

    generate(job, FakeWriter(WITHOUT_FEE, WITHOUT_FEE.replace("3.", "4."), PROPERTY_TEXT))
    saved = rejected.read_text(encoding="utf-8")
    assert WITHOUT_FEE in saved
    assert "enintään 4." in saved
    assert "lemmikit.maksu_eur_yo" in saved

    generate(job, FakeWriter(PROPERTY_TEXT))
    assert not rejected.exists()  # only the attempts of the latest run


def test_failed_regeneration_keeps_old_file(company_dir: Path) -> None:
    _, job = jobs(company_dir)
    generate(job, FakeWriter(PROPERTY_TEXT))
    before = job.path.read_text(encoding="utf-8")
    with pytest.raises(WriterError):
        generate(job, FakeWriter(*[WITHOUT_FEE] * 3))
    assert job.path.read_text(encoding="utf-8") == before


def test_talk_around_the_text_is_rejected(company_dir: Path) -> None:
    _, job = jobs(company_dir)
    writer = FakeWriter(f"```markdown\n{PROPERTY_TEXT}```", PROPERTY_TEXT)
    assert generate(job, writer).text == PROPERTY_TEXT
    assert "# Haapala" in writer.prompts[1]


def test_file_without_header_is_a_problem(company_dir: Path) -> None:
    _, job = jobs(company_dir)
    job.path.parent.mkdir(parents=True)
    job.path.write_text(PROPERTY_TEXT, encoding="utf-8")
    assert any("header" in problem for problem in text_problems(job))


def test_edited_text_is_checked_again(company_dir: Path) -> None:
    _, job = jobs(company_dir)
    generate(job, FakeWriter(PROPERTY_TEXT))
    saved = job.path.read_text(encoding="utf-8")
    job.path.write_text(saved.replace("15 €", "25 €"), encoding="utf-8")
    assert any("25" in problem for problem in text_problems(job))


def test_second_run_skips_valid_texts(
    company_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run(FakeWriter(COMPANY_TEXT, WITHOUT_FEE, PROPERTY_TEXT)) == 0
    assert "3 calls, 300 input tokens, 30 output tokens" in capsys.readouterr().out
    second = FakeWriter()
    assert run(second) == 0
    assert second.prompts == []


def test_changed_yaml_makes_text_stale(company_dir: Path) -> None:
    assert run(FakeWriter(COMPANY_TEXT, PROPERTY_TEXT)) == 0
    path = company_dir / "kohteet" / "haapala.yaml"
    path.write_text(PROPERTY.replace("eur_yo: 15", "eur_yo: 25"), encoding="utf-8")

    company, prop = jobs(company_dir)
    assert text_problems(company) == []
    assert any("out of date" in problem for problem in text_problems(prop))

    writer = FakeWriter(PROPERTY_TEXT.replace("15 €", "25 €"))
    assert run(writer) == 0
    assert len(writer.prompts) == 1


def test_changed_style_makes_property_text_stale(company_dir: Path) -> None:
    assert run(FakeWriter(COMPANY_TEXT, PROPERTY_TEXT)) == 0
    path = company_dir / "yritys.yaml"
    path.write_text(COMPANY.replace("Lämmin", "Asiallinen"), encoding="utf-8")
    for job in jobs(company_dir):
        assert any("out of date" in problem for problem in text_problems(job))


def test_yaml_formatting_does_not_change_hash(company_dir: Path) -> None:
    before = [job.source_hash for job in jobs(company_dir)]
    lines = PROPERTY.splitlines()
    reordered = "# kommentti\n" + "\n".join([lines[3], *lines[:3], *lines[4:]]) + "\n"
    (company_dir / "kohteet" / "haapala.yaml").write_text(reordered, encoding="utf-8")
    assert [job.source_hash for job in jobs(company_dir)] == before


def test_one_failed_document_does_not_stop_the_rest(
    company_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run(FakeWriter(WriterError("API down"), PROPERTY_TEXT)) == 1
    company, prop = jobs(company_dir)
    assert not company.path.exists()
    assert text_problems(prop) == []
    assert "testimokit: API down" in capsys.readouterr().err


def test_dry_run_makes_no_calls_and_lists_documents(
    company_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    writer = FakeWriter()
    assert run(writer, "--dry-run") == 0
    assert writer.prompts == []
    output = capsys.readouterr().out
    assert "testimokit\n" in output
    assert "haapala\n" in output
    assert not (company_dir / "tekstit").exists()


def test_only_and_out_limit_the_run(company_dir: Path, tmp_path: Path) -> None:
    out = tmp_path / "trial"
    assert run(FakeWriter(PROPERTY_TEXT), "--only", "haapala", "--out", str(out)) == 0
    written = [path.relative_to(out) for path in out.rglob("*.md")]
    assert written == [Path("testimokit/kohteet/haapala.md")]
    assert not (company_dir / "tekstit").exists()


def test_unknown_slug_and_invalid_corpus_are_errors(
    company_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run(FakeWriter(), "--only", "haapla") == 1
    assert "haapla" in capsys.readouterr().err
    (company_dir / "yritys.yaml").unlink()
    assert run(FakeWriter()) == 1
    assert "yritys.yaml" in capsys.readouterr().err


def test_missing_api_key_is_reported_before_any_work(
    company_dir: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert main(["--model", "fake-model"]) == 1
    assert "ANTHROPIC_API_KEY" in capsys.readouterr().err
    assert main(["--model", "fake-model", "--dry-run"]) == 0


def test_property_prompt_does_not_contain_company_rules(company_dir: Path) -> None:
    company, prop = jobs(company_dir)
    assert "hiljaisuus" in company.prompt
    assert "hiljaisuus" not in (prop.prompt + prop.system).lower()
    assert "000 123 4567" not in prop.prompt + prop.system


def test_prompt_has_the_data_and_the_style(company_dir: Path) -> None:
    _, prop = jobs(company_dir)
    assert "Lämmin ja puhutteleva." in prop.system
    for expected in ("Haapatie 4, Hopeajärvi", "maksu_eur_yo: 15", "<!-- aihe: lemmikit -->"):
        assert expected in prop.prompt


@pytest.mark.parametrize("value", ["true", "false"])
def test_prompt_explains_both_values_of_fragrance_free(company_dir: Path, value: str) -> None:
    """With only false explained, the model wrote "scented" for true as well."""
    linen = (
        "  liinavaatteet: {lakanat_sisaltyy: true, pyyhkeet_sisaltyy: true, "
        f"hajusteeton_pesu: {value}}}\n"
    )
    path = company_dir / "kohteet" / "haapala.yaml"
    path.write_text(PROPERTY + linen, encoding="utf-8")
    _, prop = jobs(company_dir)
    assert "hajusteeton_pesu true = pesuaine on hajusteetonta" in prop.prompt
    assert "false = pesuaine on hajustettua" in prop.prompt


def test_invisible_hyphens_are_removed(company_dir: Path) -> None:
    """The model sometimes adds soft hyphens, which would hide the word from the text search."""
    _, job = jobs(company_dir)
    generate(job, FakeWriter(PROPERTY_TEXT.replace("tervetulleita", "terve\u00adtulleita")))
    assert job.path.read_text(encoding="utf-8").endswith(PROPERTY_TEXT)
