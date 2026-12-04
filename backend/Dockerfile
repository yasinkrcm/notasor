FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1

# OCR desteği (taranmış PDF sayfaları için) — Türkçe + İngilizce veri
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr tesseract-ocr-tur tesseract-ocr-eng \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /srv

# Ağır paketler önce (retry + yüksek timeout): katman cache'lenir.
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install --timeout 300 --retries 20 \
    torch sentence-transformers

COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install --timeout 300 --retries 20 -r requirements.txt

COPY . .

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
