"""Semantic embedding service with SentenceTransformers primary and TF-IDF+SVD fallback."""

from __future__ import annotations

import logging
from typing import Sequence

import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

logger = logging.getLogger(__name__)


class EmbeddingService:
    """Generates L2-normalized semantic vectors for complaint descriptions."""

    def __init__(self, model_name: str = "all-MiniLM-L6-v2") -> None:
        self.model_name = model_name
        self._st_model = None
        self._st_attempted = False
        self._st_error: str | None = None

    def _try_load_sentence_transformer(self) -> bool:
        if self._st_attempted:
            return self._st_model is not None
        self._st_attempted = True
        try:
            from sentence_transformers import SentenceTransformer

            # Try local cache first so offline runs never hang on network calls
            try:
                self._st_model = SentenceTransformer(self.model_name, local_files_only=True)
                logger.info("Loaded cached SentenceTransformer model: %s", self.model_name)
                return True
            except Exception:
                self._st_model = SentenceTransformer(self.model_name)
                logger.info("Downloaded/loaded SentenceTransformer model: %s", self.model_name)
                return True
        except Exception as exc:
            self._st_error = f"{type(exc).__name__}: {exc}"
            logger.warning("SentenceTransformer unavailable (%s). Using deterministic TF-IDF fallback.", self._st_error)
            self._st_model = None
            return False

    def status(self) -> dict:
        loaded = self._st_model is not None
        return {
            "configured_model": self.model_name,
            "sentence_transformers_loaded": loaded,
            "fallback_active": not loaded,
            "fallback_method": "tfidf-svd-l2" if not loaded else None,
            "note": self._st_error if self._st_error else "Ready",
        }

    def encode(self, texts: Sequence[str], force_fallback: bool = False) -> tuple[np.ndarray, str, str]:
        """Return (L2-normalized embeddings, method_tag, disclosure_note)."""
        safe_texts = [t if t and t.strip() else "empty complaint" for t in texts]
        if not safe_texts:
            return np.zeros((0, 1), dtype=np.float32), "empty", "No texts provided"

        if not force_fallback and self._try_load_sentence_transformer():
            vectors = self._st_model.encode(safe_texts, normalize_embeddings=True, show_progress_bar=False)
            arr = np.asarray(vectors, dtype=np.float32)
            return arr, f"sentence-transformers:{self.model_name}", "Dense neural embeddings via SentenceTransformers."

        # Deterministic local fallback: TF-IDF (1-2 ngrams) + TruncatedSVD + L2 norm
        vectorizer = TfidfVectorizer(ngram_range=(1, 2), max_features=1500, sublinear_tf=True)
        tfidf = vectorizer.fit_transform(safe_texts)
        n_docs, n_feats = tfidf.shape
        if n_docs >= 4 and n_feats >= 4:
            n_components = min(96, n_docs - 1, n_feats - 1)
            if n_components >= 2:
                svd = TruncatedSVD(n_components=n_components, random_state=42)
                reduced = svd.fit_transform(tfidf)
                arr = normalize(reduced, norm="l2").astype(np.float32)
                return arr, "tfidf-svd-fallback", "Deterministic TF-IDF + TruncatedSVD local fallback (SentenceTransformers unavailable or bypassed)."

        arr = normalize(tfidf.toarray(), norm="l2").astype(np.float32)
        return arr, "tfidf-fallback", "Deterministic TF-IDF local fallback."
