"""Write the Finnish texts of the data set from the structured data with a language model.

``make corpus-texts ARGS="--model MODEL"`` costs money, so it is run by hand and never in tests
or CI. Each text is accepted only if ``check_text`` finds every fact in it and nothing invented; a
rejected text is written again with the list of problems. Only accepted texts are saved as texts,
and a new run writes only the missing and outdated ones, so an interrupted run can simply be
repeated. Rejected attempts go to ``NAME.rejected.txt`` (not in git), to show why they failed.

Every file starts with the model that wrote it and a hash of the source data. If the YAML changes,
the hash no longer matches and the text is known to be out of date.
"""

import argparse
import hashlib
import json
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import anthropic
import yaml

from guest_rag.config import ConfigError, load_anthropic_api_key
from guest_rag.corpus.facts import (
    BASICS,
    CONTACT,
    Fact,
    check_text,
    company_facts,
    property_facts,
)
from guest_rag.corpus.loader import CORPUS_DIR, CompanyCorpus, CorpusError, load_corpus
from guest_rag.corpus.models import Company, Property, Topic
from guest_rag.corpus.writer import ClaudeWriter, Completion, TextWriter, WriterError

_SYSTEM = """\
Kirjoitat suomenkielisiä ohjetekstejä majoituspaikan vieraille. Saat tiedot YAML-muodossa ja
kirjoitat niistä sujuvan markdown-tekstin.

Tyyli: {style}

Rakenne:
- Aloita suoraan otsikkorivillä "# Nimi". Älä kirjoita mitään tekstin ympärille.
- Kirjoita jokaisesta annetusta aiheesta oma kappale samassa järjestyksessä. Aloita kappale
  täsmälleen annetulla merkkirivillä <!-- aihe: ... --> ja sen jälkeen omin sanoin keksityllä
  väliotsikolla (##).
- Älä käytä numeroituja luetteloita.

Tiedot:
- Kerro jokainen annettu tieto, myös kieltävät ("syöttötuolia ei ole").
- Älä keksi lukuja, palveluita, sääntöjä tai yksityiskohtia. Älä mainitse aiheita, joita ei ole
  annettu.
- Kirjoita jokainen luku numeroin, myös 1 ja 2, ja yksikön kanssa: 15 €, 14 vrk, 50 %,
  100 Mbit/s. Kirjoita kellonajat muodossa klo 16.00.
- Hinta 0 tarkoittaa maksutonta. Kirjoita silloin "maksuton" tai "ilmainen", älä "0 €".
- Kirjoita osoite, puhelinnumero ja sähköposti täsmälleen annetussa muodossa.
- Kirjoita myönteinen ja kieltävä tieto eri lauseisiin ja mainitse asia nimeltä kummassakin.
  Älä käytä myönteisessä lauseessa sanoja "ei", "ilman" tai "erikseen".
- Älä keksi ovikoodeja tai salasanoja. Kerro vain, mistä vieras saa ne.
"""

# Explains the fields whose name alone could be misunderstood. Only the notes of the topics in the
# data are sent, so that the model does not write about the others.
_NOTES = {
    Topic.ARRIVAL: "takaraja = myöhäisin saapumisaika; aikainen = saapuminen ennen alkamisaikaa",
    Topic.DEPARTURE: "myohainen = lähtö tavallista myöhemmin",
    Topic.KEYS: "nouto = mistä avaimen saa, palautus = minne avain jätetään; "
    "koodilukko = ovikoodi lähetetään vieraalle ennen saapumista",
    Topic.PETS: "maksu lemmikiltä yöltä",
    Topic.EXTRA_GUESTS: "lisävieraat = vieraat tavallisen enimmäismäärän lisäksi",
    Topic.BEDS: "erotettavissa = parivuoteen saa kahdeksi erilliseksi sängyksi",
    Topic.LINEN: "maksu henkilöltä koskee vain niitä tekstiilejä, jotka eivät sisälly hintaan; "
    "hajusteeton_pesu true = pesuaine on hajusteetonta, false = pesuaine on hajustettua",
    Topic.CLEANING: "itse = vieras siivoaa itse; itse_tai_maksu = vieras siivoaa itse tai maksaa "
    "siivouksesta; lahtotehtavat = mitä vieraan pitää aina tehdä ennen lähtöä",
    Topic.WASTE: "paikka = missä roskikset ovat",
    Topic.CANCELLATION: "peruutus on maksuton viimeistään näin monta vuorokautta ennen saapumista, "
    "sen jälkeen veloitetaan annettu osuus varauksen hinnasta",
    Topic.INTERNET: "salasana_loytyy: viesti = salasana lähetetään viestillä ennen saapumista, "
    "reitittimen_tarra = salasana lukee reitittimen tarrassa",
    Topic.FIREWOOD: "sisaltyy = polttopuut kuuluvat hintaan; muuten maksu säkiltä",
}

_HEADER = re.compile(r"---\nmodel: (?P<model>.+)\nsource_sha256: (?P<hash>[0-9a-f]{64})\n---\n\n")


@dataclass(frozen=True)
class TextJob:
    """One text to write. ``slug`` is the company or property that the text is about."""

    slug: str
    path: Path
    system: str
    prompt: str
    facts: list[Fact]
    allowed_text: str
    source_hash: str


def _build_job(
    source: Company | Property, style: str, basics: dict[str, Any], facts: list[Fact], path: Path
) -> TextJob:
    data = source.model_dump(mode="json", by_alias=True, exclude_none=True)
    # Sorted keys: moving lines around in the YAML file does not change the hash.
    canonical = json.dumps({"data": data, "style": style}, sort_keys=True, ensure_ascii=False)

    sections = basics | data["saannot"]
    notes = [f"- {topic.value}: {_NOTES[topic]}" for topic in _NOTES if topic in sections]
    prompt = "\n".join(
        [
            f"Nimi: {source.name}",
            f"Kuvaus: {source.description}",
            "",
            "Merkkirivit tässä järjestyksessä:",
            *(f"<!-- aihe: {section} -->" for section in sections),
            "",
            "Tiedot aiheittain:",
            yaml.safe_dump(sections, allow_unicode=True, sort_keys=False),
            *(["Kenttien merkitys:", *notes] if notes else []),
        ]
    )
    return TextJob(
        slug=source.slug,
        path=path,
        system=_SYSTEM.format(style=style),
        prompt=prompt,
        facts=facts,
        allowed_text=" ".join([source.name, source.description, *map(str, basics.values())]),
        source_hash=hashlib.sha256(canonical.encode()).hexdigest(),
    )


def build_jobs(corpus: CompanyCorpus, out_dir: Path) -> list[TextJob]:
    """The company's text and one text for each property, to be written under ``out_dir``.

    A property's job contains only the property's own details and exceptions. The company's rules
    are only in the company's text, so later the search has to find the right one of the two.
    """
    company = corpus.company
    contact = company.contact.model_dump(mode="json", by_alias=True)
    path = out_dir / "yritys.md"
    jobs = [_build_job(company, company.style, {CONTACT: contact}, company_facts(company), path)]
    for prop in corpus.properties:
        basics = prop.model_dump(
            mode="json", by_alias=True, include={"address", "max_guests", "bedrooms"}
        )
        path = out_dir / "kohteet" / f"{prop.slug}.md"
        jobs.append(_build_job(prop, company.style, {BASICS: basics}, property_facts(prop), path))
    return jobs


def _body_problems(job: TextJob, text: str) -> list[str]:
    problems = check_text(text, job.facts, job.allowed_text)
    if not text.startswith("# "):
        problems.insert(0, "the text must start directly with the title line '# Name'")
    return problems


def text_problems(job: TextJob) -> list[str]:
    """What is wrong with the saved text; an empty list means that it is up to date and correct."""
    if not job.path.is_file():
        return ["text is missing"]
    saved = job.path.read_text(encoding="utf-8")
    header = _HEADER.match(saved)
    if header is None:
        return ["header with the model and source hash is missing"]
    if header["hash"] != job.source_hash:
        return ["text is out of date: the source data has changed"]
    return _body_problems(job, saved[header.end() :])


def _save(job: TextJob, model: str, text: str) -> None:
    """Write a temporary file and rename it, so that a half-written text can never remain."""
    job.path.parent.mkdir(parents=True, exist_ok=True)
    temporary = job.path.with_suffix(".tmp")
    header = f"---\nmodel: {model}\nsource_sha256: {job.source_hash}\n---\n\n"
    temporary.write_text(header + text, encoding="utf-8")
    temporary.replace(job.path)


def _save_rejected(path: Path, attempt: int, problems: list[str], text: str) -> None:
    """Add a rejected attempt to the file that a person reads to see what went wrong."""
    path.parent.mkdir(parents=True, exist_ok=True)
    reasons = "\n".join(f"- {problem}" for problem in problems)
    with path.open("a", encoding="utf-8") as file:
        file.write(f"=== Attempt {attempt} ===\n{reasons}\n\n{text}\n")


def generate(job: TextJob, writer: TextWriter, max_attempts: int = 3) -> Completion:
    """Write, check and save one text. Returns it with the tokens of all attempts together.

    Raises WriterError, leaving any earlier file as it was, if the API fails or no attempt passes.
    """
    prompt = job.prompt
    input_tokens = output_tokens = 0
    problems: list[str] = []
    rejected = job.path.with_suffix(".rejected.txt")
    rejected.unlink(missing_ok=True)
    for attempt in range(1, max_attempts + 1):
        answer = writer.write(job.system, prompt)
        input_tokens += answer.input_tokens
        output_tokens += answer.output_tokens
        text = answer.text.replace("\u00ad", "").strip() + "\n"  # no invisible hyphens
        problems = _body_problems(job, text)
        if not problems:
            _save(job, writer.model, text)
            return Completion(text, input_tokens, output_tokens)
        _save_rejected(rejected, attempt, problems, text)
        prompt = (
            f"{job.prompt}\n\nTarkistus hylkäsi edellisen version. Korjaa nämä puutteet ja "
            "kirjoita koko teksti uudelleen:\n"
            + "\n".join(f"- {problem}" for problem in problems)
            + f"\n\nEdellinen versio:\n{text}"
        )
    raise WriterError(f"rejected {max_attempts} times, last problems: {'; '.join(problems)}")


class _MeteredWriter:
    """Counts every call, also those whose text was rejected, because they cost the same."""

    def __init__(self, writer: TextWriter) -> None:
        self._writer = writer
        self.model = writer.model
        self.calls = self.input_tokens = self.output_tokens = 0

    def write(self, system: str, prompt: str) -> Completion:
        self.calls += 1
        answer = self._writer.write(system, prompt)
        self.input_tokens += answer.input_tokens
        self.output_tokens += answer.output_tokens
        return answer


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="python -m guest_rag.corpus.texts", description=__doc__)
    parser.add_argument("--model", required=True, help="for example claude-haiku-5-5")
    parser.add_argument("--only", nargs="+", metavar="SLUG", help="only these texts")
    parser.add_argument("--out", type=Path, help="write under this directory, not in corpus/")
    parser.add_argument("--dry-run", action="store_true", help="list the texts, call nothing")
    return parser.parse_args(argv)


def _select_jobs(only: list[str] | None, out: Path | None) -> list[TextJob]:
    jobs = []
    for corpus in load_corpus(CORPUS_DIR):
        out_dir = corpus.directory / "tekstit" if out is None else out / corpus.company.slug
        jobs += build_jobs(corpus, out_dir)
    if only is None:
        return jobs
    unknown = set(only) - {job.slug for job in jobs}
    if unknown:
        raise CorpusError(f"no such company or property: {', '.join(sorted(unknown))}")
    return [job for job in jobs if job.slug in only]


def main(argv: list[str] | None = None, writer: TextWriter | None = None) -> int:
    """Write the missing and outdated texts. Return 1 if any of them failed."""
    args = _parse_args(argv)
    try:
        jobs = [job for job in _select_jobs(args.only, args.out) if text_problems(job)]
        if args.dry_run:
            print(f"{len(jobs)} texts to write:", *(job.slug for job in jobs), sep="\n")
            return 0
        if writer is None:
            client = anthropic.Anthropic(api_key=load_anthropic_api_key(os.environ))
            writer = ClaudeWriter(client, args.model)
    except (ConfigError, CorpusError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1

    metered = _MeteredWriter(writer)
    failed = 0
    for job in jobs:
        try:
            generate(job, metered)
            print(f"{job.slug}: written", flush=True)
        except WriterError as e:
            failed += 1
            print(f"{job.slug}: {e}", file=sys.stderr, flush=True)
    print(
        f"{len(jobs) - failed} written, {failed} failed; {metered.calls} calls, "
        f"{metered.input_tokens} input tokens, {metered.output_tokens} output tokens"
    )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
