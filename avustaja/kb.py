"""Tietopohjan lataus: jokainen markdown-tiedoston ##-otsikko on yksi hakukappale (chunk)."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Chunk:
    id: str          # esim. "pysakointi#sahkoauton-lataus" – vakaa tunniste arviointia varten
    doc_title: str
    heading: str
    text: str

    @property
    def embed_text(self) -> str:
        return f"{self.doc_title}: {self.heading}. {self.text}"


def slugify(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def parse_markdown(path: Path) -> list[Chunk]:
    doc_title = path.stem
    chunks: list[Chunk] = []
    heading: str | None = None
    lines: list[str] = []

    def flush() -> None:
        if heading and "".join(lines).strip():
            chunks.append(Chunk(
                id=f"{path.stem}#{slugify(heading)}",
                doc_title=doc_title,
                heading=heading,
                text=" ".join(l.strip() for l in lines if l.strip()),
            ))

    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("# "):
            doc_title = line[2:].strip()
        elif line.startswith("## "):
            flush()
            heading, lines = line[3:].strip(), []
        else:
            lines.append(line)
    flush()
    return chunks


def load_knowledge_base(kb_dir: Path) -> list[Chunk]:
    chunks = [c for p in sorted(kb_dir.glob("*.md")) for c in parse_markdown(p)]
    ids = [c.id for c in chunks]
    dupes = {i for i in ids if ids.count(i) > 1}
    if dupes:
        raise ValueError(f"Tietopohjassa on päällekkäisiä otsikoita: {dupes}")
    return chunks
