"""Embedding encoder: tek noktadan yüklenir ve tüm modüller aynı modeli kullanır.

Farklı embedding modelleri aynı uzayı paylaşamaz; sorgu ve chunk embedding'i
her zaman ``settings.embedding_model`` ile üretilmelidir.
"""

from __future__ import annotations

from functools import lru_cache

from app.config import Settings, get_settings


@lru_cache(maxsize=4)
def get_encoder(model_name: str, device: str | None = None):
    """SentenceTransformer örneğini yükler (cache'li).

    Args:
        model_name: HF model adı (ör. ``BAAI/bge-m3``).
        device: ``cuda`` / ``mps`` / ``cpu``; None ise otomatik.
    """
    import torch
    from sentence_transformers import SentenceTransformer

    if device is None:
        device = "cuda" if torch.cuda.is_available() else ("mps" if torch.backends.mps.is_available() else "cpu")
    return SentenceTransformer(model_name, device=device)


def get_encoder_from_settings(settings: Settings | None = None):
    s = settings or get_settings()
    return get_encoder(s.embedding_model)
