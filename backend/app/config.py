"""Notasor merkezi konfigürasyonu.

Tüm ayarlar `.env` (varsa) ve ortam değişkenlerinden okunur;
`.env.example` tüm değişkenlerin varsayılanlarını belgeler.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

try:  # python-dotenv opsiyonel: yoksa ortam değişkenleriyle çalışır
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # pragma: no cover
    pass

PROJECT_ROOT = Path(__file__).resolve().parent


def _int_env(key: str, default: int) -> int:
    try:
        return int(os.getenv(key, default))
    except (TypeError, ValueError):
        return default


def _float_env(key: str, default: float) -> float:
    try:
        return float(os.getenv(key, default))
    except (TypeError, ValueError):
        return default


@dataclass(frozen=True)
class Settings:
    """Tek noktadan okunan proje ayarları."""

    # PostgreSQL
    db_host: str = "localhost"
    db_port: int = 5432
    db_user: str = "notasor"
    db_password: str = "notasor"
    db_name: str = "notasor"
    db_test_name: str = "notasor_test"
    db_schema: str = "public"  # eval konfigürasyonları ayrı şema kullanır

    # Embedding
    embedding_model: str = "BAAI/bge-m3"
    embedding_dim: int = 1024
    embedding_batch_size: int = 16

    # Chunking
    chunk_size: int = 500
    chunk_overlap: float = 0.15

    # Ollama LLM
    ollama_base_url: str = "http://localhost:11434"
    llm_model: str = "qwen2.5:7b"
    llm_temperature: float = 0.1

    # Retrieval
    top_k: int = 5
    hybrid_search: bool = True
    rrf_k: int = 60
    rerank_enabled: bool = False
    reranker_model: str = "BAAI/bge-reranker-v2-m3"
    # Cosine alaka eşiği: en iyi sonucun ham cosine skoru bunun altındaysa bağlam
    # verilmeyip normal sohbet cevabı üretilir (gündelik mesajlar RAG'e sokulmaz).
    min_relevance: float = 0.35

    # OCR (taranmış sayfalar)
    ocr_enabled: bool = True

    # Deneysel tekrarlanabilirlik
    seed: int = 42

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            db_host=os.getenv("POSTGRES_HOST", "localhost"),
            db_port=_int_env("POSTGRES_PORT", 5432),
            db_user=os.getenv("POSTGRES_USER", "notasor"),
            db_password=os.getenv("POSTGRES_PASSWORD", "notasor"),
            db_name=os.getenv("POSTGRES_DB", "notasor"),
            db_test_name=os.getenv("POSTGRES_TEST_DB", "notasor_test"),
            db_schema=os.getenv("POSTGRES_SCHEMA", "public"),
            embedding_model=os.getenv("EMBEDDING_MODEL", "BAAI/bge-m3"),
            embedding_dim=_int_env("EMBEDDING_DIM", 1024),
            embedding_batch_size=_int_env("EMBEDDING_BATCH_SIZE", 16),
            chunk_size=_int_env("CHUNK_SIZE", 500),
            chunk_overlap=_float_env("CHUNK_OVERLAP", 0.15),
            ollama_base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
            llm_model=os.getenv("LLM_MODEL", "qwen2.5:7b"),
            llm_temperature=_float_env("LLM_TEMPERATURE", 0.1),
            top_k=_int_env("TOP_K", 5),
            hybrid_search=os.getenv("HYBRID_SEARCH", "1") not in ("0", "false", "False"),
            rrf_k=_int_env("RRF_K", 60),
            rerank_enabled=os.getenv("RERANK_ENABLED", "0") in ("1", "true", "True"),
            reranker_model=os.getenv("RERANKER_MODEL", "BAAI/bge-reranker-v2-m3"),
            min_relevance=_float_env("MIN_RELEVANCE", 0.35),
            ocr_enabled=os.getenv("OCR_ENABLED", "1") not in ("0", "false", "False"),
            seed=_int_env("SEED", 42),
        )

    @property
    def dsn(self) -> str:
        """psycopg için DSN; ``db_schema`` public değilse search_path ayarlanır."""
        base = (
            f"host={self.db_host} port={self.db_port} user={self.db_user} "
            f"password={self.db_password} dbname={self.db_name}"
        )
        if self.db_schema and self.db_schema != "public":
            base += f" options='-c search_path={self.db_schema},public'"
        return base


def get_settings() -> Settings:
    """Varsayılan ayarları döndürür (env okumalı tek nokta)."""
    return Settings.from_env()


settings = get_settings()
