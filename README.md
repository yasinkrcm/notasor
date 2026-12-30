<div align="center">

![NotaSor](docs/banner.svg)

[![FastAPI](https://img.shields.io/badge/FastAPI-0.111+-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![Next.js](https://img.shields.io/badge/Next.js-14-000000?logo=next.js&logoColor=white)](https://nextjs.org)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16%20%2B%20pgvector-4169E1?logo=postgresql&logoColor=white)](https://github.com/pgvector/pgvector)
[![Ollama](https://img.shields.io/badge/Ollama-qwen2.5:7b-6700EE?logo=ollama&logoColor=white)](https://ollama.com)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)](https://www.docker.com)
[![Tests](https://img.shields.io/badge/tests-41%20passed-2EA043)](backend/tests)

*Tamamen yerelde çalışan RAG soru-cevap sistemi — PDF'lerinizi yükleyin, doğal dilde sorun, cevabı **kaynak sayfa numarasıyla** alın.*

</div>

Veriniz hiçbir yere çıkmaz: embedding, hibrit arama ve LLM dahil her şey sizin makinenizde çalışır.

![NotaSor sistem mimarisi](docs/architecture.svg)

## 🖥️ Uygulamadan Görünüm

**Boş durum** — logo, kısa tanıtım ve tek tıkla gönderilebilir öneri çipleri; kenar çubuğunda sağlık durumları, arama ve belge listesi:

![Boş durum — öneri çipleri ve kenar çubuğu](docs/screenshots/01-hero.png)

**Kaynaklı cevaplar** — asistan cevapları markdown olarak akar; her cevap hangi dosya, sayfa ve skorla desteklendiğini kaynak kartlarında gösterir. Sağ üstten sohbeti Markdown olarak dışa aktarabilirsiniz:

![Kaynak kartları açık sohbet](docs/screenshots/02-kaynaklar.png)

**Sohbet arama** — kenar çubuğundaki arama hem sohbet başlıklarını filtreler hem de tüm mesaj içeriğinde arar; sonuca tıklamak sohbeti açar:

![Mesaj içi arama sonuçları](docs/screenshots/03-arama.png)

## ✨ Özellikler

- **Kaynaklı, akan cevaplar**: SSE ile token-token streaming; her cevap dosya/sayfa/skor bilgili kaynak kartlarıyla gelir
- **Markdown render**: başlık, liste, kod bloğu ve tablo destekli cevaplama (react-markdown)
- **Sohbet yönetimi**: PostgreSQL'de oturum geçmişi, yeniden adlandırma, mesaj içi arama, Markdown dışa aktarma
- **Mesaj aksiyonları**: kopyala, yeniden üret, durdur (stream iptali), mesaj saati
- **Belge yönetimi**: sürükle-bırak çoklu PDF yükleme, SHA-256 ile dedupe, checkbox ile belge filtresi
- **Hibrit arama**: cosine vektör ∪ PostgreSQL FTS (Türkçe) → RRF füzyonu; opsiyonel reranker
- **Takip soruları**: "o ne zaman?" gibi sorular LLM ile geçmişe göre yeniden yazılır
- **OCR desteği**: tesseract (tur+eng) ile taranmış PDF sayfaları
- **Değerlendirme altyapısı**: 73 soruluk sentetik set, grid deneyler, judge puanlaması

## 🚀 Kurulum

### Tek komut (önerilen)

```bash
cp .env.example .env
./start.sh
```

`start.sh` üç şeyi yapar: Ollama'yı brew servisiyle başlatır (kapalıysa), `docker compose up -d` ile db + frontend konteynerlerini açar, backend'i host venv'i ile 8000 portunda başlatır.

→ **Arayüz:** http://localhost:3100 · **API docs:** http://localhost:8000/docs

### Adım adım (ilk kurulum)

```bash
# 1) Ollama + model (zaten varsa atla)
brew install ollama && brew services start ollama
ollama pull qwen2.5:7b

# 2) Docker stack: db (pgvector) + frontend
docker compose up -d

# 3) Backend — host venv'i (torch ~2.4 GB imaja inmez)
python3.12 -m venv .venv && .venv/bin/pip install -r backend/requirements.txt
cd backend && ../.venv/bin/uvicorn app.main:app --port 8000
```

### Tam konteyner modu (her şey Docker'da)

```bash
docker compose -f docker-compose.full.yml up -d --build
```

Not: Backend imajı torch nedeniyle ~2.4 GB indirir; ağ yavaşsa hibrit mod tercih edilir.

## 🔧 Yapılandırma

| Bileşen | Varsayılan | Alternatif / Nasıl |
|---|---|---|
| Embedding | `BAAI/bge-m3` (1024) | `EMBEDDING_MODEL` env |
| LLM | `qwen2.5:7b` | `llama3.1:8b` — UI'dan da seçilir |
| DB | PostgreSQL 16 + pgvector (Docker) | `POSTGRES_*` env |
| Reranker (opsiyonel) | kapalı (~2.2 GB indirme) | `RERANK_ENABLED=1` |
| OCR | açık | `OCR_ENABLED=0` |
| Frontend portu | 3100 (3000 sık çakışır) | `FRONTEND_PORT` env |

## 💬 Kullanım

1. Kenar çubuğundan PDF yükleyin (sürükle-bırak veya tıkla; aynı dosya hash ile atlanır).
2. Sorunuzu yazın — Enter gönderir, Shift+Enter yeni satır; akış sırasında **Durdur** ile iptal edebilirsiniz.
3. **Kaynaklar** bölümünü açın: dosya, sayfa, skor ve chunk metni görünür; cevabı kopyalayabilir veya yeniden üretebilirsiniz.
4. Sohbetler PostgreSQL'de saklanır: yeniden adlandırma (kalem ikonu), silme, mesaj içi arama ve Markdown dışa aktarma kenar çubuğunda/üst barda.
5. Belge filtresi (checkbox), Top K ve model seçimi ayarlardan yapılır.

CLI: `cd backend && python -m app.cli "soru"` (backend dizininden).

## 📊 Değerlendirme

```bash
python eval/generate_pdfs.py          # sentetik test PDF'leri
python eval/run_eval.py --phase all   # ingest → retrieval → answers → judge
python eval/analyze.py                # tablo + grafik + REPORT.md
```

Sonuçlar `eval/results/REPORT.md` ve grafiklerde. 73 soruluk set, 2 embedding modeli × 3 chunk boyutu × 3 top_k, 2 LLM, RAG'li/RAG'siz karşılaştırması.

**Özet:** bge-m3 retrieval MRR 0.980 (MiniLM 0.73–0.83); RAG avantajı judge ort. +0.76…+0.92; halüsinasyon llama %0 / qwen %6; ~5 sn/soru (CPU).

## ✅ Testler

```bash
cd backend && pytest          # chunking, temizleme, dedupe, hibrit retrieval, prompt
```

DB testleri ayrı `notasor_test` veritabanı kullanır (otomatik oluşturulur).

## ⚠️ Sınırlamalar

- **OCR deneysel**: kalite görüntü kalitesine bağlıdır.
- HNSW yaklaşık arama; çok küçük veride tam taramayla küçük farklar olabilir.
- CORS varsayılanı `http://localhost:3000,http://localhost:3100` — kamuya açık dağıtımda `CORS_ORIGINS` env ile daraltılmalı.
- Ollama host'ta çalışır (`OLLAMA_HOST=0.0.0.0` ile Docker'dan erişilir); konteynerli Ollama istenirse `docker-compose.full.yml`'ye servis eklenebilir.

## 🗺️ Yol Haritası

- PDF sayfa önizlemesi + kaynak bölgesinde vurgulama
- DOCX / TXT / EPUB / URL desteği
- Notlardan quiz/flashcard üretimi
- PWA + çok kullanıcılı kimlik doğrulama

## 👨‍💻 Yazar

**Yasin Karaçam** — GitHub: [@yasinkrcm](https://github.com/yasinkrcm) · Portfolio: [yasinkaracam.com](https://yasinkaracam.com)
