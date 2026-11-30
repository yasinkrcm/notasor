"""Ingest entegrasyon testleri: hash dedupe, DB'ye yükleme, boş sayfa tespiti."""

from __future__ import annotations

import psycopg
import pytest

from app.ingest import extract_pages, ingest_pdf, sha256_file


@pytest.fixture(autouse=True)
def _clean_db(test_settings):
    """Ingest testleri temiz DB ile başlar (hash dedupe deterministik olsun)."""
    with psycopg.connect(test_settings.dsn, autocommit=True) as conn, conn.cursor() as cur:
        cur.execute("TRUNCATE chunks, documents RESTART IDENTITY CASCADE")
    yield


@pytest.fixture
def ingest_settings(test_settings):
    return test_settings


class TestIngest:
    def test_sha256_file(self, sample_pdf):
        h = sha256_file(sample_pdf)
        assert len(h) == 64
        assert h == sha256_file(sample_pdf)  # deterministik

    def test_ingest_creates_document_and_chunks(self, sample_pdf, ingest_settings):
        result = ingest_pdf(sample_pdf, ingest_settings)
        assert not result.skipped
        assert result.page_count == 3
        assert result.chunk_count > 0

        with psycopg.connect(ingest_settings.dsn) as conn, conn.cursor() as cur:
            cur.execute("SELECT page_number, content FROM chunks ORDER BY id")
            rows = cur.fetchall()
        assert rows
        assert all(r[0] in (1, 2, 3) for r in rows)

    def test_duplicate_upload_skipped(self, sample_pdf, ingest_settings):
        first = ingest_pdf(sample_pdf, ingest_settings)
        second = ingest_pdf(sample_pdf, ingest_settings)
        assert not first.skipped
        assert second.skipped
        assert second.document_id == first.document_id

    def test_chunks_have_embeddings(self, sample_pdf, ingest_settings):
        ingest_pdf(sample_pdf, ingest_settings)
        with psycopg.connect(ingest_settings.dsn) as conn, conn.cursor() as cur:
            cur.execute("SELECT embedding IS NOT NULL FROM chunks LIMIT 1")
            assert cur.fetchone()[0] is True

    def test_chunk_content_matches_source_pages(self, sample_pdf, ingest_settings):
        """Chunk içerikleri, çıkarılan sayfa metinlerinin alt kümesi olmalı."""
        ingest_pdf(sample_pdf, ingest_settings)
        pages, _ = extract_pages(sample_pdf)
        with psycopg.connect(ingest_settings.dsn) as conn, conn.cursor() as cur:
            cur.execute("SELECT page_number, content FROM chunks")
            for page_no, content in cur.fetchall():
                source = pages[page_no - 1].replace("\n", " ")
                assert content.replace("\n", " ") in source

    def test_delete_document_cascades(self, sample_pdf, ingest_settings):
        from app.ingest import delete_document, get_document_by_hash
        from app.db import get_connection

        res = ingest_pdf(sample_pdf, ingest_settings)
        delete_document(res.document_id, ingest_settings)
        with get_connection(ingest_settings) as conn:
            assert get_document_by_hash(conn, sha256_file(sample_pdf)) is None
        with psycopg.connect(ingest_settings.dsn) as conn, conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM chunks WHERE document_id = %s", (res.document_id,))
            assert cur.fetchone()[0] == 0
