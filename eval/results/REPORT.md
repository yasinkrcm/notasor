# NotaSor Değerlendirme Raporu

## Retrieval (Hit@k / MRR)

| model | chunk | top_k | Hit@k | MRR |
|---|---|---|---|---|
| bge-m3 | 300 | 3 | 0.982 | 0.974 |
| bge-m3 | 300 | 5 | 1.000 | 0.978 |
| bge-m3 | 300 | 8 | 1.000 | 0.978 |
| bge-m3 | 500 | 3 | 1.000 | 0.980 |
| bge-m3 | 500 | 5 | 1.000 | 0.980 |
| bge-m3 | 500 | 8 | 1.000 | 0.980 |
| bge-m3 | 800 | 3 | 1.000 | 0.980 |
| bge-m3 | 800 | 5 | 1.000 | 0.980 |
| bge-m3 | 800 | 8 | 1.000 | 0.980 |
| paraphrase-multilingual-MiniLM-L12-v2 | 300 | 3 | 0.912 | 0.810 |
| paraphrase-multilingual-MiniLM-L12-v2 | 300 | 5 | 0.965 | 0.822 |
| paraphrase-multilingual-MiniLM-L12-v2 | 300 | 8 | 1.000 | 0.827 |
| paraphrase-multilingual-MiniLM-L12-v2 | 500 | 3 | 0.860 | 0.734 |
| paraphrase-multilingual-MiniLM-L12-v2 | 500 | 5 | 0.982 | 0.763 |
| paraphrase-multilingual-MiniLM-L12-v2 | 500 | 8 | 1.000 | 0.765 |
| paraphrase-multilingual-MiniLM-L12-v2 | 800 | 3 | 0.877 | 0.731 |
| paraphrase-multilingual-MiniLM-L12-v2 | 800 | 5 | 0.982 | 0.756 |
| paraphrase-multilingual-MiniLM-L12-v2 | 800 | 8 | 1.000 | 0.758 |

**En iyi konfigürasyon:** bge-m3, chunk=500, top_k=3 (Hit@k=1.000, MRR=0.980).
En zayıf: paraphrase-multilingual-MiniLM-L12-v2, chunk=800, top_k=3 (MRR=0.731).

Yorum: küçük chunk'lar bağlamı daraltırken büyük chunk'lar tek sayfa içinde daha zengin
bağlam taşır; ancak çok büyük chunk'lar soru ile alakasız içerik bindirip skoru düşürebilir.

## Cevap Kalitesi (LLM-as-judge, 0-2)

- RAG'li ortalama skor: 1.34
- RAG'siz ortalama skor: 0.58
- Olgusal: 1.20
- Çok adımlı: 1.00
- Dokümanda olmayan: 1.88
- Halüsinasyon oranı (dokümanda olmayan sorularda uydurma cevap): %6
- Ortalama gecikme (RAG'li, LLM dahil): 5.1 s/soru

## Grafikler

- `heatmap_hitk_*.png`, `heatmap_mrr_*.png`: konfigürasyon ısı haritaları (model bazlı)
- `rag_vs_norag.png`: RAG'li vs RAG'siz karşılaştırma
- `manual_review.csv`: manuel doğrulama için 15 örnek
