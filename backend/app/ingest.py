"""PDF ingestion: metin çıkarma, temizleme, chunking, embedding ve DB yükleme.

Pipeline:
    PDF → PyMuPDF (blok bazlı, sayfa sırasıyla) → temizleme → chunking
        → embedding (normalize) → PostgreSQL + pgvector

Her chunk tek bir sayfaya aittir; kaynak gösterimi güvenilirliği için
chunk sayfa sınırını asla aşmaz.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence

import fitz  # PyMuPDF
import numpy as np
import psycopg

from app.config import Settings, get_settings
from app.db import get_connection

ProgressCallback = Callable[[str, int, int], None]

# --- Temizleme desenleri -----------------------------------------------------

PAGE_NUMBER_LINE = re.compile(r"^\s*(?:sayfa|s\.)?\s*\d{1,4}(?:\s*/\s*\d{1,4})?\s*$", re.IGNORECASE)
HYPHEN_LINEBREAK = re.compile(r"(\w)-\s*\n\s*(\w)")
MULTI_SPACE = re.compile(r"[ \t]+")
MULTI_NEWLINE = re.compile(r"\n{3,}")


@dataclass
class Chunk:
    """Tek bir sayfaya ait metin parçası."""

    document_id: int
    page_number: int
    chunk_index: int
    content: str


@dataclass
class IngestResult:
    """Bir PDF'in ingest sonucu."""

    document_id: int | None
    filename: str
    skipped: bool
    page_count: int
    chunk_count: int
    empty_pages: list[int]


def sha256_file(path: str | Path) -> str:
    """Dosyanın SHA-256 özetini hesaplar (streaming, bellek dostu)."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def normalize_text(text: str) -> str:
    """Unicode NFC normalizasyonu uygular."""
    return unicodedata.normalize("NFC", text)


def join_hyphenated(text: str) -> str:
    """Satır sonunda bölünmüş kelimeleri (tireleme) birleştirir.

    ``kela-\nmeler`` → ``kelameler``; gerçek tireli bileşikler
    (``bilgi-\npaylaşımı``) korunur.
    """
    return HYPHEN_LINEBREAK.sub(r"\1\2", text)


def clean_page_text(text: str) -> str:
    """Tek sayfanın ham metnini temizler.

    Adımlar: NFC → tireleme birleştirme → çoklu boşluk → sayfa numarası
    satırları → fazla boş satırlar.
    """
    text = normalize_text(text)
    text = join_hyphenated(text)
    text = MULTI_SPACE.sub(" ", text)
    lines = [ln.strip() for ln in text.split("\n")]
    lines = [ln for ln in lines if ln and not PAGE_NUMBER_LINE.match(ln)]
    cleaned = "\n".join(lines)
    cleaned = MULTI_NEWLINE.sub("\n\n", cleaned)
    return cleaned.strip()


def _line_key(line: str) -> str:
    return re.sub(r"\d+", "#", line.strip().lower())


def find_repeated_lines(pages_text: Sequence[str], min_pages: int = 3, threshold: float = 0.8, max_len: int = 80) -> set[str]:
    """Tüm sayfalarda tekrarlayan başlık/altbilgi satırlarını bulur.

    Sayfa numarası gibi değişen kısımlar ``#`` ile maskelenerek sayılır.
    En az ``min_pages`` sayfalık PDF'lerde, sayfaların en az
    ``threshold`` oranında geçen kısa satırlar döndürülür.
    """
    if len(pages_text) < min_pages:
        return set()
    counts: dict[str, int] = {}
    total = len(pages_text)
    for text in pages_text:
        seen: set[str] = set()
        for ln in text.split("\n"):
            ln = ln.strip()
            if ln and len(ln) <= max_len:
                seen.add(_line_key(ln))
        for key in seen:
            counts[key] = counts.get(key, 0) + 1
    return {key for key, c in counts.items() if c / total >= threshold}


def strip_repeated_lines(text: str, repeated: set[str]) -> str:
    """Sayfadan tekrarlayan başlık/altbilgi satırlarını çıkarır."""
    if not repeated:
        return text
    lines = [
        ln for ln in text.split("\n")
        if ln.strip() and _line_key(ln) not in repeated
    ]
    return "\n".join(lines).strip()


def _ocr_page(page: "fitz.Page", settings: Settings) -> str:
    """Sayfayı görüntüye çevirip Tesseract ile metin çıkarır (Türkçe+İngilizce)."""
    import io

    import pytesseract
    from PIL import Image

    pix = page.get_pixmap(dpi=200)
    image = Image.open(io.BytesIO(pix.tobytes("png")))
    try:
        return pytesseract.image_to_string(image, lang="tur+eng")
    except pytesseract.TesseractError:
        return pytesseract.image_to_string(image, lang="eng")


def extract_pages(
    pdf_path: str | Path,
    settings: Settings | None = None,
    progress: ProgressCallback | None = None,
) -> tuple[list[str], list[int]]:
    """PDF'ten sayfa sayfa temizlenmiş metin çıkarır.

    Metin çıkmayan (taranmış) sayfalarda ``settings.ocr_enabled`` açıksa
    Tesseract OCR denenir; OCR başarısızsa sayfa uyarı listesine girer.

    Returns:
        (temizlenmiş sayfa metinleri, metin çıkarılamayan sayfa numaraları).
    """
    s = settings or get_settings()
    empty_pages: list[int] = []
    raw_pages: list[str] = []
    with fitz.open(pdf_path) as doc:
        for page_no, page in enumerate(doc, start=1):
            blocks = page.get_text("blocks")
            blocks.sort(key=lambda b: (b[1], b[0]))  # okuma sırası: üstten alta, soldan sağa
            text = "\n".join(b[4] for b in blocks if b[4].strip())
            text = clean_page_text(text)
            if len(text.strip()) < 20 and s.ocr_enabled:
                try:
                    ocr_text = clean_page_text(_ocr_page(page, s))
                    if ocr_text:
                        text = ocr_text
                except Exception as e:  # noqa: BLE001 — OCR opsiyonel, tesseract kurulu değilse sessiz geç
                    print(f"UYARI: sayfa {page_no} OCR başarısız ({e})")
            if progress:
                progress("extract", page_no, doc.page_count)
            raw_pages.append(text)
    for i, text in enumerate(raw_pages, start=1):
        if len(text.strip()) < 20:
            empty_pages.append(i)
    repeated = find_repeated_lines(raw_pages)
    pages = [strip_repeated_lines(t, repeated) if len(t.strip()) >= 20 else t for t in raw_pages]
    return pages, empty_pages


def split_sentences(page_text: str) -> list[str]:
    """Metni cümle/paragraf sınırlarına göre böler (Türkçe dostu, hafif)."""
    parts = re.split(r"(?<=[.!?…])\s+|\n\n|\n", page_text)
    return [p.strip() for p in parts if p.strip()]


def chunk_page_text(page_text: str, chunk_size: int, overlap_ratio: float) -> list[str]:
    """Tek sayfanın metnini sabit hedef boyutta, örtüşen chunk'lara böler.

    Kurallar:
        - Cümle/satır sınırlarına saygılı: tam sığan cümle bir sonraki
          chunk'a itilir; tek cümle bile ``chunk_size``'ı aşarsa sabit
          boyutla zorla bölünür.
        - Ardışık chunk'lar yaklaşık ``overlap_ratio`` oranında örtüşür
          (önceki chunk'ın sonuna sığan cümleler yeniden başlatılır;
          zorla bölünmede karakter bazlı örtüşme).
    """
    text = page_text.strip()
    if not text:
        return []

    overlap_size = int(chunk_size * overlap_ratio)
    sentences = split_sentences(text)

    chunks: list[str] = []
    current: list[str] = []

    def current_len(parts: list[str]) -> int:
        return sum(len(x) for x in parts) + max(0, len(parts) - 1)

    def flush() -> None:
        nonlocal current
        if current:
            chunks.append(" ".join(current))
            current = []

    for sent in sentences:
        if len(sent) > chunk_size:
            # Aşırı uzun cümle: mevcudu bitir, cümleyi karakter bazlı böl.
            flush()
            start = 0
            while start < len(sent):
                piece = sent[start:start + chunk_size].strip()
                if piece:
                    chunks.append(piece)
                if start + chunk_size >= len(sent):
                    break
                start += max(chunk_size - overlap_size, 1)
            continue

        if current and current_len(current) + len(sent) + 1 > chunk_size:
            # Yeni chunk: önceki chunk'ın kuyruğundan overlap tohumla.
            tail: list[str] = []
            for prev in reversed(current):
                if tail and current_len([*reversed(tail), prev]) > overlap_size:
                    break
                tail.insert(0, prev)
            flush()
            # Overlap + yeni cümle hâlâ taşarsa kuyruğu daralt.
            while tail and current_len([*tail, sent]) > chunk_size:
                tail.pop(0)
            current = tail

        current.append(sent)

    flush()
    return chunks


def embed_texts(texts: Sequence[str], settings: Settings, progress: ProgressCallback | None = None) -> np.ndarray:
    """Metinleri embedding'e çevirir; normalize edilmiş float32 dizi döndürür.

    Model tek kez yüklenir (modül düzeyinde cache). GPU (CUDA/MPS) varsa kullanılır.
    """
    from app.embeddings import get_encoder_from_settings  # yerel import: ağır modeli tembel yükle

    if not texts:
        return np.zeros((0, settings.embedding_dim), dtype=np.float32)
    batches: list[np.ndarray] = []
    batch = settings.embedding_batch_size
    n = len(texts)
    for i in range(0, n, batch):
        emb = get_encoder_from_settings(settings).encode(
            texts[i:i + batch],
            batch_size=batch,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        batches.append(np.asarray(emb, dtype=np.float32))
        if progress:
            progress("embedding", min(i + batch, n), n)
    return np.vstack(batches)


def get_document_by_hash(conn: psycopg.Connection, file_hash: str) -> int | None:
    """Aynı hash'li belge varsa id'sini, yoksa None döndürür."""
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM documents WHERE file_hash = %s", (file_hash,))
        row = cur.fetchone()
    return row[0] if row else None


def ingest_pdf(
    pdf_path: str | Path,
    settings: Settings | None = None,
    progress: ProgressCallback | None = None,
) -> IngestResult:
    """PDF'i işleyip DB'ye yükler; aynı dosya (hash) ise atlar.

    Args:
        pdf_path: PDF dosya yolu.
        settings: Geçersizse ``get_settings()``.
        progress: ``(etiket, yapıldı, toplam)`` şeklinde ilerleme bildirimi.

    Returns:
        ``IngestResult`` — ``skipped=True`` ise belge zaten yüklüydü.
    """
    path = Path(pdf_path)
    s = settings or get_settings()
    file_hash = sha256_file(path)

    with get_connection(s) as conn:
        existing = get_document_by_hash(conn, file_hash)
        if existing is not None:
            if progress:
                progress("skipped", 1, 1)
            return IngestResult(
                document_id=existing, filename=path.name, skipped=True,
                page_count=0, chunk_count=0, empty_pages=[],
            )

        if progress:
            progress("extract", 0, 1)
        pages, empty_pages = extract_pages(path, s, progress)
        page_count = len(pages)

        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO documents (filename, file_hash, page_count) VALUES (%s, %s, %s) RETURNING id",
                (path.name, file_hash, page_count),
            )
            document_id = cur.fetchone()[0]

        chunk_rows: list[tuple[int, int, str]] = []
        for page_no, text in enumerate(pages, start=1):
            for idx, content in enumerate(chunk_page_text(text, s.chunk_size, s.chunk_overlap)):
                chunk_rows.append((page_no, idx, content))
        if progress:
            progress("chunk", len(chunk_rows), len(chunk_rows))

        if chunk_rows:
            embeddings = embed_texts([c[2] for c in chunk_rows], s, progress)
            _insert_chunks(conn, document_id, chunk_rows, embeddings, s)
        conn.commit()

    if empty_pages:
        print(f"UYARI: {path.name} — metin çıkarılamayan (taranmış olabilecek) sayfalar: {empty_pages}")

    return IngestResult(
        document_id=document_id, filename=path.name, skipped=False,
        page_count=page_count, chunk_count=len(chunk_rows), empty_pages=empty_pages,
    )


def _insert_chunks(
    conn: psycopg.Connection,
    document_id: int,
    chunk_rows: list[tuple[int, int, str]],
    embeddings: np.ndarray,
    settings: Settings,
) -> None:
    """Chunk satırlarını batch insert ile yazar."""
    from pgvector.psycopg import register_vector

    register_vector(conn)
    rows = [
        (document_id, page_no, idx, content, embeddings[i])
        for i, (page_no, idx, content) in enumerate(chunk_rows)
    ]
    with conn.cursor() as cur:
        psycopg.ClientCursor  # noqa: B018  (typing: tuple yazımını doğrulama)
        cur.executemany(
            """
            INSERT INTO chunks (document_id, page_number, chunk_index, content, embedding)
            VALUES (%s, %s, %s, %s, %s)
            """,
            rows,
        )


def delete_document(document_id: int, settings: Settings | None = None) -> None:
    """Belgeyi ve tüm chunk'larını (CASCADE) siler."""
    s = settings or get_settings()
    with get_connection(s) as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM documents WHERE id = %s", (document_id,))
    conn.commit()


def list_documents(settings: Settings | None = None) -> list[dict]:
    """Yüklenen belgeleri özet olarak döndürür."""
    s = settings or get_settings()
    with get_connection(s) as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT d.id, d.filename, d.page_count, d.uploaded_at, COUNT(c.id) AS chunk_count
            FROM documents d LEFT JOIN chunks c ON c.document_id = d.id
            GROUP BY d.id ORDER BY d.uploaded_at DESC
            """
        )
        return [
            {"id": r[0], "filename": r[1], "page_count": r[2],
             "uploaded_at": r[3], "chunk_count": r[4]}
            for r in cur.fetchall()
        ]
