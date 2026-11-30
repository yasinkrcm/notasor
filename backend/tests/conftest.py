"""Pytest ortak fixture'ları: test DB (notasor_test), örnek PDF üretimi."""

from __future__ import annotations

from pathlib import Path

import psycopg
import pytest

from app.config import Settings, get_settings
from app.db import init_schema, reset_pool

TEST_DIR = Path(__file__).parent


def make_test_settings() -> Settings:
    s = get_settings()
    return s.__class__(
        **{**s.__dict__, "db_name": s.db_test_name}
    )


@pytest.fixture(scope="session")
def test_settings() -> Settings:
    """Test veritabanını (gerekirse oluşturup) hazırlar."""
    s = make_test_settings()
    admin = s.__class__(**{**s.__dict__, "db_name": "postgres"})
    with psycopg.connect(admin.dsn, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (s.db_test_name,))
            if cur.fetchone() is None:
                cur.execute(f'CREATE DATABASE "{s.db_test_name}"')
    init_schema(s)
    return s


@pytest.fixture
def clean_tables(test_settings):
    """Testten önce tabloları temizler (gerekli modüllerde açıkça kullanılır)."""
    with psycopg.connect(test_settings.dsn, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute("TRUNCATE chunks, documents RESTART IDENTITY CASCADE")
    yield


@pytest.fixture(scope="session")
def sample_pdf(tmp_path_factory) -> Path:
    """Bilinir içerikli 3 sayfalık sentetik Türkçe PDF üretir.

    İçerik testlerin bildiği yerleşimdedir: sayfa 1 'osmanlı imparatorluğu
    1299' verilir, sayfa 2 'photosentez' vb. (reportlab ile üretilir).
    """
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    path = tmp_path_factory.mktemp("pdfs") / "sample_test.pdf"
    page_texts = [
        "Osmanli Imparatorlugu 1299 yilinda Osman Gazi tarafindan kurulmustur. "
        "Baskenti ilk donemlerde Sogut ve Bursa sehirleriydi. "
        "Fatih Sultan Mehmet 1453 yilinda Istanbul'u fethetti.",
        "Fotosentez, bitkilerin gunes isigini kimyasal enerjiye donusturdugu "
        "süreçtir. Kloroplast organeli bu islemi gerceklestirir. "
        "Karbon dioksit ve su, glikoz ve oksijene donusur.",
        "Bilgisayar aglari, paket anahtarlama teknolojisi ile veri iletir. "
        "TCP protokolü güvenilir iletim saglar. "
        "Router cihazlari aglar arasi yonlendirme yapar.",
    ]
    c = canvas.Canvas(str(path), pagesize=A4)
    for text in page_texts:
        y = 750
        for line in text.split(". "):
            c.drawString(50, y, line.strip())
            y -= 40
        c.showPage()
    c.save()
    return path
