"""Read the YAML data set from ``corpus/`` and validate all of it.

Layout: ``corpus/<company>/yritys.yaml`` and ``corpus/<company>/kohteet/<property>.yaml``.
The directory and file names are the stable identifiers (slugs) of companies and properties.
"""

import re
from collections.abc import Hashable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from guest_rag.corpus.models import Company, CorpusModel, Property

# src/guest_rag/corpus/loader.py -> repository root -> corpus/
CORPUS_DIR = Path(__file__).resolve().parents[3] / "corpus"

_SLUG = re.compile(r"[a-z0-9-]+")


class CorpusError(Exception):
    """The data set is invalid. The message lists every problem found, one per line."""


@dataclass(frozen=True)
class CompanyCorpus:
    company: Company
    properties: list[Property]
    directory: Path


class _UniqueKeyLoader(yaml.SafeLoader):
    """SafeLoader that rejects a key used twice; PyYAML silently keeps the last value."""

    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict[Hashable, Any]:
        seen = set()
        for key_node, _ in node.value:
            if not isinstance(key_node, yaml.ScalarNode):
                continue  # a list or mapping as a key is rejected by PyYAML itself
            if key_node.value in seen:
                line = key_node.start_mark.line + 1
                raise yaml.YAMLError(f"duplicate key '{key_node.value}' on line {line}")
            seen.add(key_node.value)
        return super().construct_mapping(node, deep=deep)


def _load_file[M: CorpusModel](path: Path, slug: str, model: type[M]) -> M:
    if _SLUG.fullmatch(slug) is None:
        raise CorpusError(f"{path}: the name '{slug}' may only contain a-z, 0-9 and -")
    try:
        data = yaml.load(path.read_text(encoding="utf-8"), Loader=_UniqueKeyLoader)
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as e:
        raise CorpusError(f"{path}: {e}") from e
    if not isinstance(data, dict):
        raise CorpusError(f"{path}: expected keys and values")
    if "slug" in data:
        raise CorpusError(f"{path}: slug comes from the file name, remove it")
    try:
        return model.model_validate({**data, "slug": slug})
    except ValidationError as e:
        problems = [
            f"{path}: {'.'.join(str(part) for part in error['loc'])}: {error['msg']}"
            for error in e.errors()
        ]
        raise CorpusError("\n".join(problems)) from e


def load_property(path: Path) -> Property:
    """Load one property file. Raises CorpusError."""
    return _load_file(path, path.stem, Property)


def _name_problems(where: Path, names: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    problems = []
    for name in names:
        if name.casefold() in seen:
            problems.append(f"{where}: two entries have the same name '{name}'")
        seen.add(name.casefold())
    return problems


def load_company(directory: Path) -> CompanyCorpus:
    """Load one company and its properties, sorted by slug.

    Raises CorpusError listing the problems of every file, not only the first one.
    """
    problems: list[str] = []
    company: Company | None = None
    try:
        company = _load_file(directory / "yritys.yaml", directory.name, Company)
    except CorpusError as e:
        problems.append(str(e))

    properties: list[Property] = []
    for path in sorted((directory / "kohteet").glob("*.yaml")):
        try:
            properties.append(load_property(path))
        except CorpusError as e:
            problems.append(str(e))
    problems += _name_problems(directory, (p.name for p in properties))

    if company is None or problems:
        raise CorpusError("\n".join(problems))
    return CompanyCorpus(company, properties, directory)


def load_corpus(root: Path) -> list[CompanyCorpus]:
    """Load every company under ``root``, sorted by slug. Raises CorpusError like above."""
    if not root.is_dir():
        raise CorpusError(f"Corpus directory not found: {root}")
    companies: list[CompanyCorpus] = []
    problems: list[str] = []
    for directory in sorted(path for path in root.iterdir() if path.is_dir()):
        try:
            companies.append(load_company(directory))
        except CorpusError as e:
            problems.append(str(e))
    problems += _name_problems(root, (c.company.name for c in companies))
    if problems:
        raise CorpusError("\n".join(problems))
    if not companies:
        raise CorpusError(f"No companies in {root}")
    return companies
