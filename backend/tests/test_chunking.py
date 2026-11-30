"""Chunking birim testleri: sayfa sınırı, overlap, boş sayfa."""

from __future__ import annotations

from app.ingest import chunk_page_text, split_sentences


class TestChunking:
    def test_basic_chunking_produces_chunks(self):
        text = "Cümle bir burada. " * 40  # ~720 char
        chunks = chunk_page_text(text, chunk_size=500, overlap_ratio=0.15)
        assert len(chunks) > 1
        assert all(c.strip() for c in chunks)

    def test_chunks_respect_target_size(self):
        text = "Kısa cümle. " * 100
        chunks = chunk_page_text(text, chunk_size=500, overlap_ratio=0.15)
        for c in chunks[:-1]:
            assert len(c) <= 500 + 100  # tolerans: overlap ekleme payı

    def test_sentence_boundary_respected(self):
        text = "Birinci cümle burada. " * 30
        chunks = chunk_page_text(text, chunk_size=500, overlap_ratio=0.15)
        for c in chunks:
            # Cümle ortasından kırılma yok: her chunk cümle başı/sonu ile bitmeli
            assert c.startswith("Birinci") and c.rstrip().endswith("burada.")

    def test_short_text_single_chunk(self):
        text = "Bu çok kısa bir metin."
        chunks = chunk_page_text(text, chunk_size=500, overlap_ratio=0.15)
        assert chunks == [text]

    def test_empty_text_no_chunks(self):
        assert chunk_page_text("", 500, 0.15) == []
        assert chunk_page_text("   \n  ", 500, 0.15) == []

    def test_overlap_exists_between_chunks(self):
        text = ". ".join(f"Oncu cumle numarasi {i} burada uzuyor" for i in range(40)) + "."
        chunks = chunk_page_text(text, chunk_size=500, overlap_ratio=0.15)
        assert len(chunks) >= 3
        # Ardışık chunk'larda ortak içerik olmalı (cümle düzeyinde overlap)
        assert any(w in chunks[1] for w in chunks[0].split()[-8:])

    def test_long_sentence_force_split(self):
        text = "kelime " * 200  # ~1400 char, tek cümle, cümle sınırı yok
        chunks = chunk_page_text(text, chunk_size=500, overlap_ratio=0.15)
        assert len(chunks) >= 2
        assert all(len(c) <= 500 + 50 for c in chunks)

    def test_sentences_splitter_handles_paragraphs(self):
        parts = split_sentences("İlk paragraf cümlesi.\n\nİkinci paragraf metni.\nÜçüncü satır.")
        assert len(parts) >= 2
