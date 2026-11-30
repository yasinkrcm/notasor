"""PostgreSQL + pgvector bağlantısı ve idempotent şema kurulumu."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

import psycopg
from psycopg_pool import ConnectionPool

from app.config import Settings, get_settings

_pools: dict[str, ConnectionPool] = {}


def get_pool(settings: Settings | None = None) -> ConnectionPool:
    """DSN başına tek ConnectionPool döndürür (eval şemaları dahil)."""
    global _pools
    s = settings or get_settings()
    if s.dsn not in _pools or _pools[s.dsn].closed:
        _pools[s.dsn] = ConnectionPool(s.dsn, min_size=1, max_size=4, open=True)
    return _pools[s.dsn]


def reset_pool() -> None:
    """Testler arasında havuzları kapatır."""
    global _pools
    for pool in _pools.values():
        if not pool.closed:
            pool.close()
    _pools = {}


@contextmanager
def get_connection(settings: Settings | None = None) -> Iterator[psycopg.Connection]:
    """Havuzdan bağlantı alır; blok çıkışında havuza geri verir."""
    pool = get_pool(settings)
    with pool.connection() as conn:
        yield conn


def init_schema(settings: Settings | None = None) -> None:
    """Şemayı idempotent şekilde oluşturur.

    Vektör boyutu ayarlardaki ``embedding_dim`` değerinden okunur; farklı bir
    embedding modeli/boyutu kullanılırsa tablo boyutu ona göre kurulur.
    Aynı boyutla tekrar çağrılması zararsızdır.
    """
    s = settings or get_settings()
    with get_connection(s) as conn, conn.cursor() as cur:
        cur.execute("CREATE EXTENSION IF NOT EXISTS vector")
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS documents (
              id SERIAL PRIMARY KEY,
              filename TEXT NOT NULL,
              file_hash TEXT UNIQUE,
              page_count INT,
              uploaded_at TIMESTAMPTZ DEFAULT now()
            )
            """
        )
        cur.execute(
            f"""
            CREATE TABLE IF NOT EXISTS chunks (
              id SERIAL PRIMARY KEY,
              document_id INT REFERENCES documents(id) ON DELETE CASCADE,
              page_number INT NOT NULL,
              chunk_index INT NOT NULL,
              content TEXT NOT NULL,
              embedding vector({s.embedding_dim})
            )
            """
        )
        cur.execute(
            """
            CREATE INDEX IF NOT EXISTS chunks_embedding_hnsw
              ON chunks USING hnsw (embedding vector_cosine_ops)
            """
        )
        cur.execute(
            """
            CREATE INDEX IF NOT EXISTS chunks_document_id_idx
              ON chunks (document_id)
            """
        )
        # Hibrit arama için tam metin kolonu (Türkçe konfig; yoksa simple'a düşer).
        try:
            cur.execute(
                """
                ALTER TABLE chunks ADD COLUMN IF NOT EXISTS content_tsv tsvector
                  GENERATED ALWAYS AS (to_tsvector('turkish', content)) STORED
                """
            )
            cur.execute("CREATE INDEX IF NOT EXISTS chunks_content_tsv_gin ON chunks USING gin (content_tsv)")
        except psycopg.errors.UndefinedObject:
            conn.rollback()
            cur.execute(
                """
                ALTER TABLE chunks ADD COLUMN IF NOT EXISTS content_tsv tsvector
                  GENERATED ALWAYS AS (to_tsvector('simple', content)) STORED
                """
            )
            cur.execute("CREATE INDEX IF NOT EXISTS chunks_content_tsv_gin ON chunks USING gin (content_tsv)")
    conn.commit()


def drop_all(settings: Settings | None = None) -> None:
    """Testlerde temiz başlangıç için tabloları düşürür."""
    s = settings or get_settings()
    with get_connection(s) as conn, conn.cursor() as cur:
        cur.execute("DROP TABLE IF EXISTS chunks CASCADE")
        cur.execute("DROP TABLE IF EXISTS documents CASCADE")
    conn.commit()
