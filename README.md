# NotaSor 📄

Tamamen **yerelde** çalışan RAG (Retrieval-Augmented Generation) soru-cevap sistemi.
PDF'lerinizi yükleyin, doğal dilde soru sorun — cevabı **kaynak sayfa numarasıyla** alın.
Veriniz hiçbir yere çıkmaz: embedding, arama ve LLM dahil her şey sizin makinenizde çalışır.

## Mimari

```
frontend/  (Next.js 14 — sohbet arayüzü, sohbet geçmişi, belge yönetimi)
   │  fetch + SSE (Aynı origin üzerinden /api/* proxy'si)
   ▼
backend/   (FastAPI — RAG pipeline'ı)
   ├─ ingest:  PDF → PyMuPDF (+OCR tesseract) → temizleme → chunking
   │           → embedding (sentence-transformers) → PostgreSQL + pgvector
   ├─ search:  hibrit = cosine vektör + PostgreSQL FTS (türkçe) → RRF füzyonu
   │           (opsiyonel: bge-reranker-v2-m3 ile yeniden sıralama)
   ├─ chat:    sohbet geçmişi PostgreSQL'de; takip soruları LLM ile yeniden yazılır
   └─ llm:     Ollama /api/chat (streaming, temperature 0.1)
```

| Bileşen | Varsayılan | Alternatif |
|---|---|---|
| Embedding | `BAAI/bge-m3` (1024) | `paraphrase-multilingual-MiniLM-L12-v2` (384) |
| LLM | `qwen2.5:7b` | `llama3.1:8b` |
| DB | PostgreSQL 16 + pgvector (Docker) | — |
| Reranker (opsiyonel) | `BAAI/bge-reranker-v2-m3` | kapatılabilir |

## Kurulum

### Önerilen: hibrit mod (db + frontend konteyner, backend + Ollama host)

```bash
cp .env.example .env

# 1) Host'ta Ollama ve modeller (zaten varsa atla)
brew install ollama && ollama serve &
ollama pull qwen2.5:7b

# 2) db + frontend konteynerleri
docker compose up -d

# 3) Backend'i host venv'iyle çalıştır (torch ~2.4 GB imaja indirilmez)
python3.12 -m venv .venv && .venv/bin/pip install -r backend/requirements.txt
cd backend && ../.venv/bin/uvicorn app.main:app --port 8000

# → frontend: http://localhost:3100
# → backend API: http://localhost:8000/docs
```

### Tam konteyner modu (her şey Docker'da)

```bash
docker compose -f docker-compose.full.yml up -d --build
docker exec notasor-backend pip install -r /srv/requirements.txt  # ilk build'e dahil
```

Not: Backend imajı torch nedeniyle ~2.4 GB indirir; ağ yavaşsa hibrit mod tercih edilir.

## Yerel geliştirme (Docker'sız)

```bash
docker compose up -d db              # sadece db
ollama serve &                        # host Ollama
cd backend && ../.venv/bin/uvicorn app.main:app --reload --port 8000
cd frontend && npm run dev -- -p 3100
```

Not: Varsayılan frontend portu 3100 (3000 sık çakışır); `.env`'de `FRONTEND_PORT` ile değiştirilir.

## Kullanım

1. Kenar çubuğundan PDF yükleyin (çoklu; aynı dosya hash ile atlanır).
2. Sohbet edin — cevap akan şekilde gelir, **📚 Kaynaklar** bölümü tıklayınca açılır
   (dosya, sayfa, skor, chunk metni).
3. Sohbet geçmişi PostgreSQL'de saklanır; kenar çubuğundan oturumlar arasında geçiş
   yapabilir, silebilirsiniz. Takip soruları ("o ne zaman?") geçmiş kullanılarak
   otomatik yeniden yazılır.
4. Belge filtresi (checkbox), Top K ve model seçimi ayarlardan yapılır.

CLI: `cd backend && python -m app.cli "soru"` (backend dizininden).

## Değerlendirme

```bash
python eval/generate_pdfs.py          # sentetik test PDF'leri
python eval/run_eval.py --phase all   # ingest → retrieval → answers → judge
python eval/analyze.py                # tablo + grafik + REPORT.md
```

Sonuçlar `eval/results/REPORT.md` ve grafiklerde. 73 soruluk set, 2 embedding
modeli × 3 chunk boyutu × 3 top_k, 2 LLM, RAG'li/RAG'siz karşılaştırması.

**Özet:** bge-m3 retrieval MRR 0.980 (MiniLM 0.73–0.83); RAG avantajı
judge ort. +0.76…+0.92; halüsinasyon llama %0 / qwen %6; ~5 sn/soru (CPU).

## Testler

```bash
cd backend && pytest          # chunking, temizleme, dedupe, hibrit retrieval, prompt
```

DB testleri ayrı `notasor_test` veritabanı kullanır (otomatik oluşturulur).

## Sınırlamalar

- **OCR deneysel**: tesseract kuruluysa (Docker imajında kurulu) taranmış sayfalar okunur;
  kalite görüntü kalitesine bağlıdır.
- HNSW yaklaşık arama; çok küçük veride tam taramayla küçük farklar olabilir.
- Reranker kapalı gelir (~2.2 GB model indirmesi); `RERANK_ENABLED=1` ile açılır.
- CORS varsayılanı `http://localhost:3000,http://localhost:3100` — kamuya açık dağıtımda
  `CORS_ORIGINS` env ile daraltılmalı.
- Ollama host'ta çalışır (kullanıcı tercihi, D25); konteynerli Ollama istenirse
  `docker-compose.full.yml`'ye servis eklenebilir.

## Sonraki Adımlar

- Kimlik doğrulama ve çok kullanıcılı oturumlar
- Sesli giriş / TTS
- Değerlendirme setinin gerçek (kullanıcı) PDF'leriyle genişletilmesi
