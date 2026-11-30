# NotaSor — Uygulama Planı

**Hedef:** Yüklenen PDF'ler hakkında Türkçe/İngilizce doğal dil sorularını, cevabı **kaynak sayfa numarasıyla** veren, tamamen yerelde çalışan bir RAG soru-cevap sistemi.

## Mimari

```
PDF → PyMuPDF (sayfa sayfa, blok bazlı) → temizleme → chunking (sayfa no korunur)
    → embedding (sentence-transformers, normalize) → PostgreSQL + pgvector (HNSW)

Soru → embedding → cosine top_k (+ belge filtresi)
     → prompt (bağlam + [Dosya | Sayfa] başlıkları) → Ollama (/api/chat, stream)
     → cevap + yapısal kaynak listesi
```

## Aşamalar

### Aşama 0 — Plan, iskelet, DB
- Görevler: git init, PLAN/DECISIONS/PROGRESS, requirements.txt, docker-compose.yml (pgvector), .env.example, config.py, db.py (idempotent init_schema, config'den vektör boyutu).
- Kabul: `docker compose up -d` ile DB kalkar; `init_schema()` çift koşuda hatasız.
- Risk: pgvector imaj sürümü, port çakışması → farklı port belirlenebilir.

### Aşama 1 — Ingest
- Görevler: SHA-256 dedupe; blok bazlı metin çıkarma; temizleme (NFC, tireleme, tekrarlayan başlık/altbilgi, sayfa no); chunking (500 char, %15 overlap, cümle sınırı, tek sayfa); taranmış sayfa uyarısı; callback; delete_document.
- Kabul: örnek PDF ingest edilir; aynı PDF ikinci kez yüklenince atlanır; chunk'lar sayfa sınırını aşmaz (pytest ile).
- Risk: bge-m3 ilk indirme ~2 GB → bildirilir; sentence-transformers cache ~/.cache.

### Aşama 2 — Retrieval
- Görevler: search(query, top_k, document_ids, min_score) → pgvector cosine (`<=>`).
- Kabul: bilinen soru için doğru sayfa ilk 5'te; birim testleri yeşil.
- Risk: HNSW yaklaşık sonuçlar → küçük veride efektif (ef_search default yeterli).

### Aşama 3 — Generation
- Görevler: Ollama HTTP `/api/chat`, temperature=0.1, streaming; sistem promptu; `[Dosya: x | Sayfa: n]` bağlam başlıkları; yapısal kaynak dönüşü; anlaşılır hata mesajları; basit CLI.
- Kabul: CLI'da RAG'li cevap + kaynak sayfa; dokümanda olmayan soruda "Dokümanda bu bilgi bulunamadı."
- Risk: Ollama/model yok → net hata + çözüm önerisi; LLM'in doküman dışı cevabı → prompt + absent testleri.

### Aşama 4 — Streamlit Arayüz
- Görevler: sohbet akışı (session_state), kenar çubuğu (çoklu upload, belge listesi/silme, filtre, top_k, model seçimi), `st.cache_resource` embedding, progress bar, `st.write_stream`, "Kaynaklar" expander.
- Kabul: uçtan uca senaryo (yükle → sor → kaynakları gör → belge sil).
- Risk: model yeniden yükleme maliyeti → cache_resource.

### Aşama 5 — Değerlendirme
- Görevler: 3–4 test PDF (sentetik/kamuya açık), questions.json (40–50 soru, ≥%15 absent); matris chunk {300,500,800} × top_k {3,5,8}; chunk boyutu başına ayrı pgvector şeması; Hit@k, MRR, LLM-as-judge (0/1/2), kaynak doğruluğu, halüsinasyon oranı, gecikme; RAG vs RAG'siz, 2 embedding modeli, 2 LLM; analyze.py (tablo + ısı haritası + çubuk grafik); manual_review.csv; REPORT.md.
- Kabul: tüm deneyler koşar; sonuçlar `eval/results/` altında.
- Risk: eval uzun sürer → batch embedding, ölçülebilir gecikme; judge yanlılığı → seed 0, rubrik, 15 örneklik manuel doğrulama.

### Aşama 6 — Dokümantasyon ve cila
- Görevler: README (kurulum, kullanım, mimari diyagramı, eval özeti, sınırlamalar), tip/docstring turu, tam pytest, son commit.
- Kabul: tek komutla kurulabilir; testler yeşil; git geçmişi temiz.

## Testler
pytest: chunking (sayfa sınırı, overlap, boş sayfa), temizleme (tireleme, tekrarlayan başlık, sayfa no, NFC), hash dedupe (test DB: notasor_test), retriever (fixture, filtre, min_score), generator (prompt formatı, bulunamadı — mock).
