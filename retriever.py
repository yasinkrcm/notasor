"""Vektör arama: cosine benzerlik ile top_k retrieval."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np

from config import Settings, get_settings
from db import get_connection


@dataclass
class SearchHit:
    """Tek bir retrieval sonucu."""

    document_id: int
    filename: str
    page_number: int
    chunk_index: int
    content: str
    score: float  # cosine benzerliği: 1'e yakın = benzer


def search(
    query: str,
    top_k: int | None = None,
    document_ids: Sequence[int] | None = None,
    min_score: float | None = None,
    settings: Settings | None = None,
) -> list[SearchHit]:
    """Soruya en benzer chunk'ları cosine benzerlikle arar.

    Args:
        query: Kullanıcı sorusu.
        top_k: Kaç sonuç dönsün (varsayılan: settings.top_k).
        document_ids: Sadece bu belgelerde ara (opsiyonel filtre).
        min_score: Bu skorun altındaki sonuçları at (opsiyonel).
        settings: Geçersizse ``get_settings()``.

    Returns:
        Skora göre azalan ``SearchHit`` listesi.
    """
    s = settings or get_settings()
    k = top_k or s.top_k

    from ingest import embed_texts  # tembel import: model yükleme maliyeti tek seferlik

    qvec = embed_texts([query], s)[0]

    sql = """
        SELECT c.document_id, d.filename, c.page_number, c.chunk_index, c.content,
               1 - (c.embedding <=> %s::vector) AS score
        FROM chunks c
        JOIN documents d ON d.id = c.document_id
        WHERE 1=1
    """
    params: list = [qvec.tolist()]
    if document_ids is not None:
        sql += " AND c.document_id = ANY(%s)"
        params.append(list(document_ids))
    if min_score is not None:
        sql += " AND 1 - (c.embedding <=> %s::vector) >= %s"
        params.append(qvec.tolist())
        params.append(min_score)
    sql += " ORDER BY c.embedding <=> %s::vector LIMIT %s"
    params.extend([qvec.tolist(), k])

    with get_connection(s) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()

    return [
        SearchHit(
            document_id=r[0], filename=r[1], page_number=r[2],
            chunk_index=r[3], content=r[4], score=float(r[5]),
        )
        for r in rows
    ]
