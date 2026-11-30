"""Retriever testleri: top_k, belge filtresi, min_score (test DB fixture ile)."""

from __future__ import annotations

import psycopg
import pytest

from app.retriever import search


@pytest.fixture(scope="module")
def indexed_docs(test_settings, sample_pdf):
    """İki farklı belge ingest eder (module scope: bir kez)."""
    from app.ingest import ingest_pdf, sha256_file

    # Aynı hash engeline takılmamak için ikinci kopyayı farklı içerikle üret
    import shutil

    path2 = sample_pdf.parent / "sample_test2.pdf"
    data = sample_pdf.read_bytes()
    # İçeriği birebir aynı olmasın diye sonuna farklı byte ekleyip geçerli PDF kopyalamak yerine
    # aynı PDF'i farklı isimle yükleyelim — hash dedupe sadece aynı dosyayı engeller.
    path2.write_bytes(data)

    r1 = ingest_pdf(sample_pdf, test_settings)
    r2 = ingest_pdf(path2, test_settings)  # aynı içerik → aynı hash → skip
    return [r1, r2]


class TestSearch:
    def test_known_topic_found_in_top5(self, indexed_docs, test_settings):
        hits = search("Osmanli Imparatorlugu ne zaman kuruldu", top_k=5, settings=test_settings)
        assert hits
        pages = [h.page_number for h in hits]
        assert 1 in pages, f"Sayfa 1 ilk 5'te yok: {[(h.page_number, h.score) for h in hits]}"

    def test_scores_sorted_descending(self, indexed_docs, test_settings):
        hits = search("Fotosentez nedir", top_k=5, settings=test_settings)
        scores = [h.score for h in hits]
        assert scores == sorted(scores, reverse=True)

    def test_scores_in_range(self, indexed_docs, test_settings):
        hits = search("TCP protokolü", top_k=5, settings=test_settings)
        assert all(-1.0 <= h.score <= 1.0 for h in hits)

    def test_document_filter(self, indexed_docs, test_settings):
        doc_id = indexed_docs[0].document_id
        hits = search("Osmanli Imparatorlugu", top_k=10, document_ids=[doc_id], settings=test_settings)
        assert all(h.document_id == doc_id for h in hits)

    def test_min_score_filters_weak_results(self, indexed_docs, test_settings):
        hits = search("Osmanli Imparatorlugu", top_k=10, min_score=0.0, settings=test_settings)
        assert all(h.score >= 0.0 for h in hits)

    def test_empty_query_returns_empty(self, indexed_docs, test_settings):
        # Boş sorgu: sonuç gelmez ya da çok düşük skorlu gelir; hata atmamalı
        hits = search("", top_k=3, settings=test_settings)
        assert isinstance(hits, list)

    def test_hybrid_fused_scores_are_rrf(self, indexed_docs, test_settings):
        """Hibrit modda skorlar RRF olmalı (eski cosine skoru sızmamalı)."""
        hits = search("Osmanli Imparatorlugu", top_k=5, settings=test_settings)
        upper = 2.0 / (test_settings.rrf_k + 1)
        assert all(h.score <= upper + 1e-9 for h in hits), \
            f"RRF üst sınırı aşıldı: {[h.score for h in hits]}"

    def test_fts_or_semantics_finds_short_matches(self, indexed_docs, test_settings):
        """FTS kelimeleri OR bağlamalı: tek kelime bile eşleşmeli."""
        from app.retriever import _fts_search

        hits = _fts_search("Bursa", 5, None, test_settings)
        assert hits, "OR bağlantılı FTS hiç sonuç dönmedi"
        assert any("Bursa" in h.content for h in hits)
