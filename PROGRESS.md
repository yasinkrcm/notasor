# PROGRESS — İlerleme Notları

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
