"""Retrieval: vektör arama, hibrit arama (BM25+vektör RRF) ve reranking.

- ``search()``: ayarlara göre vektör-only veya hibrit arama yapar.
- Hibrit: PostgreSQL full-text (ts_rank, 'turkish' config) + cosine vektör
  sonuçlarının Reciprocal Rank Fusion ile birleştirilmesi.
- Reranking: ``bge-reranker-v2-m3`` CrossEncoder ile adayları yeniden sıralama
  (opsiyonel; model yüklenemezse sessizce vektör sırasına düşer).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from app.config import Settings, get_settings
from app.db import get_connection


@dataclass
class SearchHit:
    """Tek bir retrieval sonucu."""

    document_id: int
    filename: str
    page_number: int
    chunk_index: int
    content: str
    score: float  # cosine benzerliği veya füzyon skoru
    vector_score: float | None = None  # ham cosine; hybrid/rerank sonrası alaka eşiği için korunur

    @property
    def key(self) -> tuple[int, int, int]:
        """Chunk kimliği (belge, sayfa, indeks)."""
        return (self.document_id, self.page_number, self.chunk_index)


def _vector_search(
    query: str,
    k: int,
    document_ids: Sequence[int] | None,
    min_score: float | None,
    s: Settings,
) -> list[SearchHit]:
    from app.ingest import embed_texts  # tembel import: model yükleme maliyeti tek seferlik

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

    with get_connection(s) as conn, conn.cursor() as cur:
        cur.execute(sql, params)
        rows = cur.fetchall()

    return [
        SearchHit(
            document_id=r[0], filename=r[1], page_number=r[2],
            chunk_index=r[3], content=r[4], score=float(r[5]),
            vector_score=float(r[5]),
        )
        for r in rows
    ]


def _fts_search(query: str, k: int, document_ids: Sequence[int] | None, s: Settings) -> list[SearchHit]:
    """PostgreSQL full-text arama; kelimeler OR bağlanır (AND değil, yoksa kısa eşleşme kaybolur).

    Skor = eşleşen kelime ts_rank'lerinin toplamı; 'turkish' konfig yoksa 'simple'.
    """
    words = [w for w in query.split() if w][:8]
    if not words:
        return []
    last_error: Exception | None = None
    for config in ("turkish", "simple"):
        # Her kelime için ayrı plainto_tsquery, OR ile; skor = ts_rank toplamı.
        conds = " OR ".join(
            f"c.content_tsv @@ plainto_tsquery('{config}', %s)" for _ in words
        )
        rank = " + ".join(
            f"ts_rank(c.content_tsv, plainto_tsquery('{config}', %s))" for _ in words
        )
        sql = f"""
            SELECT c.document_id, d.filename, c.page_number, c.chunk_index, c.content,
                   ({rank}) AS score
            FROM chunks c
            JOIN documents d ON d.id = c.document_id
            WHERE {conds}
        """
        params: list = words + words
        if document_ids is not None:
            sql += " AND c.document_id = ANY(%s)"
            params.append(list(document_ids))
        sql += " ORDER BY score DESC LIMIT %s"
        params.append(k)
        try:
            with get_connection(s) as conn, conn.cursor() as cur:
                cur.execute(sql, params)
                rows = cur.fetchall()
            return [
                SearchHit(
                    document_id=r[0], filename=r[1], page_number=r[2],
                    chunk_index=r[3], content=r[4], score=float(r[5]),
                )
                for r in rows
            ]
        except psycopg.errors.UndefinedObject as e:  # konfig yok → simple'a düş
            last_error = e
            continue
    raise last_error  # pragma: no cover — simple her kurulumda vardır


def _rrf_fuse(rankings: list[list[SearchHit]], rrf_k: int, top_k: int) -> list[SearchHit]:
    """Reciprocal Rank Fusion: skor = Σ 1/(rrf_k + rank)."""
    fused: dict[tuple[int, int, int], tuple[float, SearchHit]] = {}
    for ranking in rankings:
        for rank, hit in enumerate(ranking, start=1):
            score = 1.0 / (rrf_k + rank)
            if hit.key in fused:
                prev_score, prev_hit = fused[hit.key]
                fused[hit.key] = (prev_score + score, prev_hit)
            else:
                fused[hit.key] = (score, hit)
    ordered = sorted(fused.values(), key=lambda x: x[0], reverse=True)
    results: list[SearchHit] = []
    for fused_score, hit in ordered[:top_k]:
        # Orijinal cosine/ts_rank skoru, füzyon skoruyla değiştirilir.
        results.append(
            SearchHit(
                document_id=hit.document_id, filename=hit.filename,
                page_number=hit.page_number, chunk_index=hit.chunk_index,
                content=hit.content, score=fused_score,
                vector_score=hit.vector_score,
            )
        )
    return results


def _rerank(query: str, hits: list[SearchHit], s: Settings) -> list[SearchHit]:
    """CrossEncoder ile adayları yeniden sıralar; hata durumunda dokunmadan döner."""
    if not hits:
        return hits
    try:
        from sentence_transformers import CrossEncoder

        model = _get_reranker(s.reranker_model)
        pairs = [(query, h.content) for h in hits]
        scores = model.predict(pairs)
        for hit, score in zip(hits, scores):
            hit.score = float(score)
        return sorted(hits, key=lambda h: h.score, reverse=True)
    except Exception as e:  # noqa: BLE001 — reranker opsiyonel, hata akışı bozmasın
        print(f"UYARI: reranker kullanılamadı ({e}); vektör sırası korunuyor.")
        return hits


def _get_reranker(model_name: str):
    from functools import lru_cache

    @lru_cache(maxsize=2)
    def load(name: str):
        from sentence_transformers import CrossEncoder

        return CrossEncoder(name)

    return load(model_name)


def search(
    query: str,
    top_k: int | None = None,
    document_ids: Sequence[int] | None = None,
    min_score: float | None = None,
    settings: Settings | None = None,
) -> list[SearchHit]:
    """Ayarlara göre arama: hibrit (BM25+vektör RRF) veya salt vektör.

    Reranking açıksa aday havuzu (top_k × 4) yeniden sıralanır ve top_k döner.
    """
    s = settings or get_settings()
    k = top_k or s.top_k

    if not s.hybrid_search:
        hits = _vector_search(query, k, document_ids, min_score, s)
        return _rerank(query, hits, s) if s.rerank_enabled else hits

    candidate_k = max(k * 4, 20) if s.rerank_enabled else k * 3
    vec_hits = _vector_search(query, candidate_k, document_ids, min_score, s)
    fts_hits = _fts_search(query, candidate_k, document_ids, s)
    fused = _rrf_fuse([vec_hits, fts_hits], s.rrf_k, k)
    return _rerank(query, fused, s) if s.rerank_enabled else fused
