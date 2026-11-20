"""Käsittelyputki: luokittelu -> haku -> luonnos -> päätös (ihmisen tarkistettavaksi / ihmiselle).

Mikään polku ei lähetä viestiä vieraalle. Lähetys tapahtuu vain API:n approve-kutsussa.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .config import Settings
from .llm import AssistantLLM, Classification, Draft, LLMUnavailable
from .retrieval import Retriever, SearchHit

# Sääntöpohjainen turvaverkko kielimallin rinnalla: jos jokin näistä esiintyy, viesti
# merkitään kiireelliseksi riippumatta mallin luokasta. Väärä hälytys on halpa, ohitus kallis.
URGENT_PATTERNS = [
    r"\b112\b", r"tulipal", r"palaa\b", r"savua", r"häkä", r"vesivuo", r"vuotaa", r"tulvi",
    r"sähkökatk", r"sähköt poikki", r"ei sähköä", r"lukossa ulkona", r"ovi ei aukea",
    r"emme pääse sisään", r"en pääse sisään", r"ei pääse sisään", r"loukkaant", r"ambulanssi",
    r"kaasu", r"\bfire\b", r"\bsmoke\b", r"\bleak", r"flood", r"power (cut|outage)",
    r"locked out", r"can'?t get in", r"emergency",
]
_URGENT_RE = re.compile("|".join(URGENT_PATTERNS), re.IGNORECASE)


def rule_based_urgent(text: str) -> str | None:
    m = _URGENT_RE.search(text)
    return m.group(0) if m else None


@dataclass
class ProcessResult:
    status: str                     # "pending_review" | "needs_human"
    classification: Classification | None
    hits: list[SearchHit]
    draft: Draft | None
    escalation_reasons: list[str] = field(default_factory=list)
    urgent: bool = False


class Pipeline:
    def __init__(self, settings: Settings, llm: AssistantLLM, retriever: Retriever):
        self.s = settings
        self.llm = llm
        self.retriever = retriever

    def process(self, message: str, guest_name: str = "") -> ProcessResult:
        reasons: list[str] = []
        hits = self.retriever.search(message, self.s.top_k)

        keyword = rule_based_urgent(message)
        try:
            cls = self.llm.classify(message)
        except LLMUnavailable as e:
            return ProcessResult("needs_human", None, hits, None, [f"Luokittelu epäonnistui: {e}"],
                                 urgent=bool(keyword))

        urgent = cls.category == "kiireellinen" or keyword is not None
        if urgent:
            if keyword and cls.category != "kiireellinen":
                reasons.append(f"Hälytyssana viestissä: '{keyword}'")
            reasons.append("Kiireellinen tapaus: ihminen hoitaa heti, avustaja ei vastaa itse")
            # Haetut ohjeet näytetään henkilökunnalle apuna, mutta luonnosta ei tehdä.
            return ProcessResult("needs_human", cls, hits, None, reasons, urgent=True)

        if cls.confidence < self.s.min_classification_confidence:
            reasons.append(f"Luokittelu epävarma ({cls.confidence:.2f})")
        top = hits[0].score if hits else 0.0
        if top < self.s.min_retrieval_score:
            reasons.append(f"Tietopohjasta ei löytynyt selvää osumaa (paras {top:.2f})")
            return ProcessResult("needs_human", cls, hits, None, reasons)

        try:
            draft = self.llm.draft(message, guest_name, cls, hits)
        except LLMUnavailable as e:
            return ProcessResult("needs_human", cls, hits, None, reasons + [f"Luonnos epäonnistui: {e}"])

        if not draft.answerable:
            reasons.append(f"Tietopohja ei riitä: {draft.missing_info or 'ei tarkennettu'}")
        elif not draft.used_source_ids:
            reasons.append("Luonnos ei viittaa yhteenkään lähteeseen")

        status = "needs_human" if reasons else "pending_review"
        # Pelkkä huomio ei siirrä viestiä ihmiselle, mutta se näytetään tarkistajalle.
        notes = [f"Huomio tarkistajalle: {draft.missing_info}"] if draft.answerable and draft.missing_info else []
        return ProcessResult(status, cls, hits, draft, reasons + notes)
