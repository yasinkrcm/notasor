# Özet Metrikler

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

En iyi: bge-m3, chunk=500, top_k=3 (MRR=0.980)