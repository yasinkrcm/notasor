# NotaSor 📄

Tamamen **yerelde** çalışan RAG (Retrieval-Augmented Generation) soru-cevap sistemi.
PDF'lerinizi yükleyin, doğal dilde soru sorun — cevabı **kaynak sayfa numarasıyla** alın.
Veriniz hiçbir yere çıkmaz: embedding, arama ve LLM dahil her şey sizin makinenizde çalışır.

## Mimari

```
PDF → PyMuPDF (sayfa sayfa, blok bazlı) → temizleme (NFC, tireleme, başlık/altbilgi)
    → chunking (500 char, %15 overlap, tek sayfa garantisi)
    → embedding (sentence-transformers, normalize)
    → PostgreSQL + pgvector (HNSW, cosine)

Soru → embedding → cosine top_k (+ belge filtresi, min_score)
     → prompt ([Dosya: x | Sayfa: n] başlıklı bağlam) → Ollama (/api/chat, streaming)
     → cevap + yapısal kaynak listesi
```

| Bileşen | Varsayılan | Alternatif |
|---|---|---|
| Embedding | `BAAI/bge-m3` (1024) | `paraphrase-multilingual-MiniLM-L12-v2` (384) |
| LLM | `qwen2.5:7b` | `llama3.1:8b` |
| DB | PostgreSQL 16 + pgvector (Docker) | — |

## Kurulum

```bash
# 1) Veritabanı
docker compose up -d

# 2) Python bağımlılıkları (Python 3.11+ önerilir)
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 3) Ollama + LLM modeli
brew install ollama          # veya https://ollama.com
ollama serve &
ollama pull qwen2.5:7b       # ~4.7 GB

# 4) Ayarlar
cp .env.example .env         # gerekirse düzenleyin

# 5) Çalıştır
streamlit run app.py
```

## Kullanım

1. Kenar çubuğundan PDF yükleyin → "Yükle ve İndeksle" (progress bar ile).
2. Ana ekranda sorunuzu yazın → cevap akan şekilde gelir.
3. Cevap altındaki **📚 Kaynaklar** bölümünde dosya, sayfa, benzerlik skoru ve chunk metnini görün.
4. Kenar çubuğundan belge filtresi, `top_k` ve model seçimi yapabilir; belge silebilirsiniz.

CLI kullanımı:

```bash
python cli.py "Osmanlı Devleti hangi yıl kuruldu?"
python cli.py --doc-ids 1 --top-k 3 "Fotosentez nedir?"
```

Dokümanda olmayan sorularda sistem `Dokümanda bu bilgi bulunamadı.` der.

## Değerlendirme

```bash
python eval/generate_pdfs.py          # sentetik test PDF'leri (3 doküman)
python eval/run_eval.py --phase all   # ingest → retrieval → answers → judge
python eval/analyze.py                # tablo + grafik + REPORT.md
```

Sonuçlar `eval/results/` altında: `REPORT.md`, ısı haritaları (Hit@k, MRR),
`rag_vs_norag.png`, `manual_review.csv` (15 soruluk manuel doğrulama örneği).

Deney matrisi: chunk {300, 500, 800} × top_k {3, 5, 8}; 2 embedding modeli, 2 LLM;
RAG'li vs RAG'siz. Metrikler: Hit@k, MRR, LLM-as-judge (0/1/2), kaynak doğruluğu,
halüsinasyon oranı, gecikme. 73 soru (%22 dokümanda olmayan).

**Özet sonuçlar** (sentetik set, tam detay `eval/results/REPORT.md`):

| Deney | Sonuç |
|---|---|
| Retrieval — bge-m3 | Hit@k = 1.000, MRR = 0.980 (tüm konfigürasyonlarda) |
| Retrieval — MiniLM | MRR 0.73–0.83 (bge-m3'ten belirgin düşük) |
| RAG vs RAG'siz (llama3.1:8b) | Judge ort. **1.93** vs **1.01** (+0.92) |
| RAG vs RAG'siz (qwen2.5:7b) | Judge ort. **1.34** vs **0.58** (+0.76) |
| Halüsinasyon (absent sorular) | llama: %0, qwen: %6 uydurma cevap |
| Gecikme | ~5 s/soru (CPU, 7-8B model) |

En iyi konfigürasyon: **bge-m3 + chunk 500 + top_k 3–5 + llama3.1:8b**.
Chunk boyutunun retrieval üzerinde etkisi sınırlı (dokümanlar kısa sayfalı);
embedding modeli belirleyici etken.

## Testler

```bash
pytest -q   # chunking, temizleme, dedupe, retriever, prompt formatı
```

DB testleri ayrı bir `notasor_test` veritabanı kullanır (otomatik oluşturulur).

## Sınırlamalar

- **OCR yok**: Taranmış (görüntü tabanlı) PDF'lerde metin çıkmaz; boş sayfalar uyarıyla raporlanır.
- **Tek dilli ağırlık**: Türkçe odaklı; İngilizce de çalışır ama soru seti Türkçe.
- **HNSW yaklaşık arama**: Çok küçük veri setlerinde tam tarama ile küçük farklar olabilir.
- **Chunk sayfa sabitliği**: Sayfa sonunda kısa chunk'lar oluşabilir; sayfa aşımı bilinçli olarak yasak.
- **LLM gecikme**: CPU'da 7B model soru başına ~5-20 sn; GPU/MPS varsa hızlanır.

## Sonraki Adımlar

- Hibrit arama: BM25 + vektör, RRF füzyonu (tam kelimeler ve olası adlar için).
- Reranking: `bge-reranker-v2-m3` ile top_k genişletip yeniden sıralama.
- Sohbet geçmişiyle soru yeniden yazma ("o ne zaman?" gibi takip soruları için).
