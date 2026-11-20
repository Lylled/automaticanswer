"""Upotusvektorihaku. Paikallinen monikielinen malli + kosinisamankaltaisuus numpylla.

~50 kappaleen tietopohjalle erillinen vektoritietokanta olisi ylimitoitettu; Retriever-
rajapinnan takana toteutuksen voi vaihtaa (pgvector, Qdrant...) muuttamatta muuta koodia.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import numpy as np

from .kb import Chunk


@dataclass(frozen=True)
class SearchHit:
    chunk: Chunk
    score: float


class Retriever(Protocol):
    def search(self, query: str, k: int) -> list[SearchHit]: ...


class Embedder:
    """sentence-transformers-kääre. E5-mallit vaativat 'query:'/'passage:'-etuliitteet."""

    def __init__(self, model_name: str):
        self.model_name = model_name
        self._model = None
        self._e5 = "e5" in model_name.lower()

    def _load(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer  # raskas import vasta tarvittaessa
            self._model = SentenceTransformer(self.model_name)
        return self._model

    def encode(self, texts: list[str], kind: str) -> np.ndarray:
        if self._e5:
            texts = [f"{kind}: {t}" for t in texts]
        return self._load().encode(texts, normalize_embeddings=True, convert_to_numpy=True)


class VectorRetriever:
    def __init__(self, chunks: list[Chunk], embedder: Embedder, cache_dir: Path | None = None):
        self.chunks = chunks
        self.embedder = embedder
        self.matrix = self._build_index(cache_dir)

    def _build_index(self, cache_dir: Path | None) -> np.ndarray:
        key = hashlib.sha256(json.dumps(
            [self.embedder.model_name] + [c.embed_text for c in self.chunks]
        ).encode()).hexdigest()[:16]
        cache = cache_dir / f"index-{key}.npy" if cache_dir else None
        if cache and cache.exists():
            return np.load(cache)
        matrix = self.embedder.encode([c.embed_text for c in self.chunks], kind="passage")
        if cache:
            cache.parent.mkdir(parents=True, exist_ok=True)
            np.save(cache, matrix)
        return matrix

    def search(self, query: str, k: int) -> list[SearchHit]:
        q = self.embedder.encode([query], kind="query")[0]
        scores = self.matrix @ q
        order = np.argsort(-scores)[:k]
        return [SearchHit(self.chunks[i], float(scores[i])) for i in order]
