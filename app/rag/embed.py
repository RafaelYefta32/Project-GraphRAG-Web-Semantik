"""Model Sentence-BERT tunggal (dimuat sekali, dipakai linker & intent classifier)."""

from __future__ import annotations

import threading

import numpy as np

from ..config import SBERT_MODEL

_model = None
_lock = threading.Lock()


def model():
    global _model
    with _lock:
        if _model is None:
            from sentence_transformers import SentenceTransformer

            _model = SentenceTransformer(SBERT_MODEL, device="cpu")
    return _model


def encode(texts: list[str]) -> np.ndarray:
    """Embedding ternormalisasi -> cosine similarity = dot product."""
    if not texts:
        return np.zeros((0, 384), dtype=np.float32)
    return model().encode(texts, normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False)
