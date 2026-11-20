"""Keskitetyt asetukset. Kaikki voi ylikirjoittaa ympäristömuuttujilla."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    llm_model: str = os.getenv("AVUSTAJA_LLM_MODEL", "claude-opus-5-5")
    # Luokittelu on helppo tehtävä -> matala effort (nopea ja halpa).
    classify_effort: str = os.getenv("AVUSTAJA_CLASSIFY_EFFORT", "low")
    draft_effort: str = os.getenv("AVUSTAJA_DRAFT_EFFORT", "medium")

    embed_model: str = os.getenv("AVUSTAJA_EMBED_MODEL", "BAAI/bge-m3")
    kb_dir: Path = Path(os.getenv("AVUSTAJA_KB_DIR", ROOT / "tietopohja"))
    data_dir: Path = Path(os.getenv("AVUSTAJA_DATA_DIR", ROOT / "data"))

    top_k: int = int(os.getenv("AVUSTAJA_TOP_K", "4"))
    # Jos paras hakuosuma jää tämän alle, viesti menee suoraan ihmiselle ilman luonnosta.
    # Kalibroitu bge-m3:lle (eval/run_eval.py --retrieval-only): 0.45 ei estä yhtään
    # vastattavaa kysymystä. Hakupisteet eivät erota tietopohjan ulkopuolisia kysymyksiä
    # luotettavasti, joten varsinainen tarkistus on luonnosmallin answerable-kenttä.
    # HUOM: kynnys on mallikohtainen – kalibroi uudelleen, jos vaihdat upotusmallia.
    min_retrieval_score: float = float(os.getenv("AVUSTAJA_MIN_RETRIEVAL_SCORE", "0.45"))
    min_classification_confidence: float = float(os.getenv("AVUSTAJA_MIN_CONFIDENCE", "0.6"))

    @property
    def db_path(self) -> Path:
        return self.data_dir / "avustaja.sqlite3"


settings = Settings()
