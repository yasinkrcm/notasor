# DECISIONS — Tasarım Kararları ve Gerekçeleri

| # | Karar | Gerekçe |
|---|-------|---------|
| D1 | LangChain/LlamaIndex **kullanılmaz**; pymupdf, sentence-transformers, psycopg, requests ile doğrudan kod | Öğrenme/değerlendirme projesi; framework bağımlılığı hata ayıklamayı zorlaştırır. Tüm akış ~600 satır okunabilir Python. |
| D2 | Python 3.12 venv (sistem Python 3.15 değil) | torch/sentence-transformers wheel ekosistemi 3.15 için henüz tam değil; 3.12 yaygın destekleniyor. |
| D3 | `pgvector/pgvector:pg16` Docker imajı | Sıfır kurulum pgvector;Postgres 16 + HNSW index desteği. |
| D4 | Embedding: `BAAI/bge-m3` (1024, varsayılan); alternatif `paraphrase-multilingual-MiniLM-L12-v2` (384) | bge-m3 Türkçe dahil çok dilli, güçlü; MiniLM hızlı/küçük karşılaştırma için. Görev gereği. |
| D5 | Chunk: 500 char, %15 overlap, cümle sınırı, tek sayfa garantisi | Görev spesifikasyonu; chunk'ın kaynağı (sayfa) kesin olmalı ki kaynak gösterme güvenilir olsun. Sayfa aşımı yok → atlatma yapılır. |
| D6 | Tekrarlayan başlık/altbilgi: tüm sayfalarda (≥3 sayfa) ≥%80 geçen ≤80 char satırlar silinir | Basit, verimli, çoğu akademik PDF'te yeterli; OCR dışı ilk sürüm için makul. |
| D7 | Eval'de chunk boyutu başına **ayrı pgvector şeması** (`eval_c300` vb.) | Ana veri korunur; tablo çoğaltmaya göre daha izole; drop ile temiz silinir. |
| D8 | LLM-as-judge: judge = farklı model (llama3.1:8b, yoksa mevcut ikinci model, o da yoksa bge yerine qwen2.5:7b) | Bias azaltmak için cevap üreticiden farklı model tercih edilir; sıcaklık 0, rubrik promptu, seed sabit. |
| D9 | Eval PDF'leri: reportlab ile üretilen sentetik Türkçe ders notu/makale içerikleri | Telifsiz, sorularla tam eşleşen kontrol edilebilir içerik; kamuya açık PDF bulmak fragil. |
| D10 | Ollama kurulu değildi → `brew install ollama` ile kuruldu; model pull'u ilk kullanımda | Görev gereği yerel LLM şart; brew, macOS'ta standart yol. |
| D11 | Streaming: requests ile Ollama NDJSON satır satır okuma | Ek bağımlılık (httpx/aiohttp) gereksiz; Streamlit `st.write_stream` için yeterli. |
| D12 | psycopg (3) bağlantı havuzu | pgvector tip desteği psycopg 3'te resmi; basit pool yeterli (tek kullanıcı arayüz). |
| D13 | Soru embedding'i ve chunk embedding aynı modelden | Farklı model embedding uzayları karşılaştırılamaz; config'den tek kaynak. |
| D14 | Halüsinasyon cevap canonical metni: "Dokümanda bu bilgi bulunamadı." | Görev spesifikasyonu; eval'de bu metni birebir arama + judge kontrolü. |
| D15 | Absent sorularda judge skoru deterministik: cevap canonical "bulunamadı" metnini içeriyorsa 2, aksi 0 | LLM-as-judge referans cevapsız sorularda güvenilmez; davranış testi deterministik olmalı. RAG'siz baseline'da "bilmiyorum" içermesi yeterli. |
| D16 | Judge çapraz model: qwen cevapları llama ile, llama cevapları qwen ile puanlandı | Bias azaltma; yine de çapraz değerlendirme çifte standart riski taşır — `manual_review.csv` ile manuel doğrulama için 15 örnek üretildi. |
| D17 | Eval soru seti 73 soru (hedef 40-50 idi) | 3 doküman × sayfa başına kapsayıcı sorular yazılınca doğal olarak büyüdü; absent oranı %22 (hedef ≥%15). Fazlası metrik güvenilirliğini artırır. |
| D18 | Streamlit yerine FastAPI + Next.js (App Router) | Kullanıcı isteği; backend/frontend ayrımı, sürdürülebilir arayüz, SSE ile streaming. |
| D19 | Sohbet geçmişi PostgreSQL'de (chat_sessions/chat_messages, sources JSONB) | Kalıcı, sorgulanabilir, silme CASCADE; localStorage yerine çok cihaz uyumlu. |
| D20 | Takip soruları LLM ile yeniden yazılır (son 3 tur) | "O ne zaman?" gibi zamirli sorular retrieval'da başarısız; küçük prompt maliyeti, hata durumunda orijinal soru kullanılır. |
| D21 | Hibrit arama: PostgreSQL FTS (türkish konfig, kelimeler OR) + cosine, RRF (k=60) | plainto_tsquery AND bağladığı için çok kelimeli sorularda boş döner; OR + ts_rank toplamı ve RRF tam eşleşmeleri kurtarır. |
| D22 | Reranking opsiyonel (RERANK_ENABLED, aday havuzu top_k×4) | bge-reranker-v2-m3 ~2.2 GB; model yoksa akış sessizce vektör sırasına düşer. |
| D23 | OCR: boş sayfalarda Tesseract (tur+eng, 200 DPI), OCR_ENABLED ile kapatılabilir | Docker imajında kurulu; yerelde tesseract yoksa sayfa uyarıyla atlanır. |
| D24 | Frontend port 3000 meşgulse 3100 kullanılır | Kullanıcının diğer Next.js projeleriyle çakışmaması için. |
| D25 | Ollama Docker'dan çıkarıldı, host'ta çalışır (`ollama serve`) | Kullanıcı tercihi ("ollama localde olsun dockerda inmesin"); 9.6 GB model indirmesi tekrarlanmaz, GPU/MPS host'ta doğrudan kullanılır. Backend konteynerden `host.docker.internal:11434` ile erişir. |
| D26 | İki compose modu: docker-compose.yml (hibrit: db+frontend konteyner, backend+Ollama host) ve docker-compose.full.yml (her şey konteyner) | Backend imajı torch (~2.4 GB) indirdiği için ağ yavaşken hibrit mod dakikalar içinde ayağa kalkar; tam konteyner modu dağıtım/tekrarlanabilirlik için korunur. |
| D27 | CORS varsayılanı localhost:3000/3100, CORS_ORIGINS env ile genişletilir/daraltılır | Güvenli öntanımlı; production'da tek origin beklenir. |
