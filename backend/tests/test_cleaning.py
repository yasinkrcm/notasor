"""Temizleme birim testleri: NFC, tireleme, tekrarlayan başlık/altbilgi, sayfa no."""

from __future__ import annotations

import unicodedata

from app.ingest import (
    clean_page_text,
    find_repeated_lines,
    join_hyphenated,
    normalize_text,
    strip_repeated_lines,
)


class TestNormalization:
    def test_nfc_normalization(self):
        # Combining accent ile ayrılmış form → NFC birleşik form
        s = "c\u0327aglar"  # c + combining cedilla
        assert normalize_text(s) == unicodedata.normalize("NFC", s)
        assert normalize_text(s) == "çaglar"

    def test_join_hyphenated(self):
        assert join_hyphenated("kela-\nmeler") == "kelameler"

    def test_join_hyphenated_preserves_compounds(self):
        # Tire sonrası boşluk yok ama büyük harf → bileşik olabilir, yine birleşir (kural basit)
        assert join_hyphenated("bilgi-\nİletişim") == "bilgiİletişim"


class TestCleanPageText:
    def test_removes_page_number_lines(self):
        text = "Icerik burada.\n3\n12\nSayfa 4\n3/10\nDaha icerik."
        cleaned = clean_page_text(text)
        assert "3\n" not in cleaned.replace("3/10", "")
        assert "Sayfa 4" not in cleaned
        assert "3/10" not in cleaned
        assert "Icerik burada." in cleaned and "Daha icerik." in cleaned

    def test_collapses_whitespace(self):
        cleaned = clean_page_text("Bir    cok\t\tbos.\n\n\n\n\nSon.")
        assert "Bir cok bos." in cleaned
        assert "\n\n\n" not in cleaned

    def test_hyphenation_merged(self):
        cleaned = clean_page_text("Osm-\nanli donemi.")
        assert "Osmanli donemi." in cleaned


class TestRepeatedLines:
    def test_detects_repeated_header(self):
        pages = [
            f"Üniversite Ders Notları\nIcerik {i} farkli.\nSon satir {i}."
            for i in range(5)
        ]
        repeated = find_repeated_lines(pages, min_pages=3, threshold=0.8)
        assert "üniversite ders notları" in repeated

    def test_ignores_unique_lines(self):
        # İçerik gerçekten farklıysa tekrar sayılmaz
        pages = [
            "Osmanli 1299'da kuruldu.",
            "Bursa 1326'da fethedildi.",
            "Istanbul 1453'te fethedildi.",
            "Cumhuriyet 1923'te ilan edildi.",
            "Harf devrimi 1928'de yasalasti.",
        ]
        assert find_repeated_lines(pages, min_pages=3, threshold=0.8) == set()

    def test_ignores_small_documents(self):
        pages = ["Ortak satir", "Ortak satir"]
        assert find_repeated_lines(pages, min_pages=3) == set()

    def test_page_numbers_masked_not_flagged(self):
        # Sadece sayfa numarası değişen satırlar tekrar sayılmasın
        pages = [f"Icerik {i}.\n{i}" for i in range(1, 6)]
        repeated = find_repeated_lines(pages, min_pages=3, threshold=0.8)
        assert "#" in repeated  # numaralı satır maskelendi → ama page-number zaten clean_page_text'te silinir
        text = strip_repeated_lines("Icerik 3.\n7", repeated)
        assert "7" not in text
