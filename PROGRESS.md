# PROGRESS — İlerleme Notları

## Aşama 3 — Generation ✅
- `generator.py`: Ollama `/api/chat` streaming, sistem promptu, `[Dosya: x | Sayfa: n]` bağlam başlıkları, yapısal kaynak dönüşü, anlaşılır hata mesajları (bağlantı yok / model 404).
- `cli.py`: terminal soru-cevap + kaynak listesi.
- Kabul: CLI'da "Osmanlı hangi yıl kuruldu?" → "1299" + Sayfa 1 (skor 0.728); "Paris Antlaşması hangi yıl imzalandı?" → "Dokümanda bu bilgi bulunamadı."

## Aşama 4 — Arayüz ✅
- `app.py`: çoklu PDF upload + progress, belge listesi/silme/filtre, top_k + model seçimi, `st.cache_resource` embedding, `st.write_stream` akan cevap, açılır Kaynaklar bölümü.
- Smoke test: headless koşum HTTP 200, log hatasız; uçtan uca senaryo (yükle→sor→kaynak→sil) pipeline bileşenleri CLI + testlerle doğrulandı.

## Aşama 5 — Değerlendirme ✅
- Soru seti: 73 soru (54 olgusal, 3 çok adımlı, 16 dokümanda olmayan = %22).
- 6 ayrı pgvector şeması (2 embedding modeli × 3 chunk boyutu); 9 konfig × 2 model retrieval deneyi.
- LLM-as-judge çapraz model (qwen↔llama), 4 CSV tam puanlı.
- **Sonuçlar** (`eval/results/REPORT.md`):
  - bge-m3: Hit@k=1.000, MRR=0.980 (tüm konfiglerde) — MiniLM: MRR 0.73-0.83
  - RAG avantajı: llama 1.93↔1.01, qwen 1.34↔0.58 (judge ort. 0-2)
  - Halüsinasyon: llama %0, qwen %6; gecikme ~5 s/soru (CPU)
- Not: soru seti hedeflenen 40-50 yerine 73 soru oldu; missing kalmadı.
- Düzeltilen: analyze.py'da `f` değişkeninin formatter'ı gölgellemesi.

## Aşama 1 — Ingest ✅
- `ingest.py`: SHA-256 dedupe, blok bazlı çıkarma, temizleme (NFC, tireleme, çoklu boşluk, sayfa no satırları, tekrarlayan başlık/altbilgi), chunking (500 char, %15 overlap, cümle sınırı, tek sayfa), boş sayfa tespiti, callback, delete_document/list_documents.
- `embeddings.py`: model tek kez yüklenir (lru_cache); CUDA/MPS/CPU otomatik.
- **Bulunan ve düzeltilen hatalar:**
  - `split_sentences` cümleleri birleştiriyordu (buf mantığı) → tek cümle döndürüyordu; her token ayrı cümle olacak şekilde yeniden yazıldı.
  - `chunk_page_text` overlap hesabında `sentences.index(sent)` duplicate cümlelerde yanlış indeks veriyordu → kuyruk-tohumlama yaklaşımıyla yeniden yazıldı.
  - pytest fixture sıralaması: module-scoped ingest fixture'ı autouse truncate'ten önce çalışıp verileri siliyordu → `clean_tables` artık modül bazında açık kullanılıyor.
- Kabul: 36/36 test yeşil (13.6 sn, model cache'li).

## Aşama 2 — Retrieval ✅
- `retriever.py`: pgvector cosine (`<=>`), top_k, `document_ids` filtresi, `min_score`.
- DSN-bazlı bağlantı havuzu (eval şemaları için gerekti).
- Kabul: "Osmanlı ne zaman kuruldu" için doğru sayfa ilk 5'te; filtre/min_score testleri yeşil.

## Aşama 0 — Plan, iskelet, DB ✅
- `git init` yapıldı; PLAN.md, DECISIONS.md, .gitignore, requirements.txt, docker-compose.yml, .env.example, config.py, db.py yazıldı.
- Ortam kurulumu: Docker zaten vardı; `brew install python@3.12 ollama` ile Python 3.12 venv (.venv) ve Ollama kuruldu. Sistem Python 3.15'ti; torch uyumu için 3.12 seçildi (D2).
- Ollama ilk pull denemesi DNS hatasıyla başarısız oldu, ağ düzeldikten sonra tekrar başlatıldı (modeller arka planda iniyor).
- `docker compose up -d` → notasor-db ayağa kalktı (healthy).
- `init_schema()` iki kez koşuldu, idempotent — hatasız.
- Not: `psycopg[pool]` extra'sı ilk koşuda eksik fark edildi, requirements'a eklendi.
- Kabul kriterleri: ✅ DB kalktı, ✅ init_schema idempotent.

## Aşama 7 — Docker + FastAPI/Next.js yeniden yapılandırma ✅
- **Yapı**: `backend/` (FastAPI, `app/` paketi, tests) + `frontend/` (Next.js 14). Streamlit kaldırıldı.
- **Docker**: db + ollama + backend + frontend servisleri; model/veri named volume'lar; healthcheck'ler.
- **Sohbet geçmişi**: `chat_sessions`/`chat_messages` (PostgreSQL, sources JSONB); oturum listeleme/geçiş/silme; ilk kullanıcı mesajı oturum başlığı olur.
- **Takip sorusu yeniden yazma**: geçmişin son 3 turu ile LLM rewrite; hata durumunda orijinal soru.
- **Hibrit arama**: PostgreSQL FTS (türkish konfig; `plainto_tsquery` AND sorunu → kelime bazlı OR + ts_rank toplamı) + cosine → RRF (k=60).
  - Bulunan ve düzeltilen hata: `_rrf_fuse` füzyon skorunu hit'e yazmıyordu (eski cosine skoru sızıyordu) → regresyon testi eklendi.
- **Reranking**: `bge-reranker-v2-m3` CrossEncoder, `RERANK_ENABLED=0` varsayılan; model yoksa sessiz düşüş.
- **OCR**: metin çıkmayan sayfalarda Tesseract (tur+eng, 200 DPI); Docker imajında kurulu, `OCR_ENABLED` ile yönetilir.
- **Doğrulama**: backend 38/38 test yeşil; `uvicorn` health/chat/sessions uçları canlı test edildi; SSE akışı frontend proxy üzerinden uçtan uca koştu; Next.js production build başarılı.
- **Not**: frontend varsayılan portu 3000'de kullanıcının başka konteyneri vardı → 3100 ile test edildi.

## Aşama 8 — Dağıtım modları ve doğrulama ✅
- **Ollama host'a alındı** (D25, kullanıcı tercihi): konteyner kaldırıldı; backend `host.docker.internal:11434` üzerinden erişir; 9.6 GB model yeniden indirilmez.
- **İki compose modu** (D26): `docker-compose.yml` = hibrit (db+frontend konteyner, backend+Ollama host — torch indirmesi yok, hızlı kalkar); `docker-compose.full.yml` = her şey konteyner (dağıtım için).
- **CORS** env ile yapılandırılabilir güvenli varsayılana alındı (D27).
- **Bulunan ve düzeltilen**: Next.js standalone rewrite destination'ı build-time'da gömülüyor → frontend Dockerfile'a `ARG API_URL` eklendi (varsayılan host backend'i).
- **Doğrulama**: `docker compose up -d` (db healthy + frontend up), backend host venv'inde çalışıyor, `GET /api/health` frontend proxy üzerinden `{"db":true,"ollama":true}` döndü; uçtan uca SSE chat testi: doğru cevap + kaynak (sayfa 2, RRF skoru 0.0328 — hibrit arama aktif). Backend 38/38 test yeşil.
