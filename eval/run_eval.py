"""Notasor değerlendirme koşucusu.

Deneyler (checkpoint'lı, her adım CSV'ye yazılır):
  1) ingest   : her (embedding modeli, chunk boyutu) için ayrı pgvector şemasına ingest
  2) retrieval: 9 konfigürasyon (chunk {300,500,800} × top_k {3,5,8}) Hit@k + MRR
  3) answers  : RAG'li cevaplar (LLM başına) + RAG'siz baseline
  4) judge    : LLM-as-judge 0/1/2 skorları

Kullanım:
  python eval/run_eval.py --phase all
  python eval/run_eval.py --phase retrieval
  python eval/run_eval.py --phase answers --llm qwen2.5:7b
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import time
from pathlib import Path

EVAL_DIR = Path(__file__).parent
BACKEND_DIR = EVAL_DIR.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

RESULTS_DIR = EVAL_DIR / "results"
QUESTIONS = json.loads((EVAL_DIR / "questions.json").read_text(encoding="utf-8"))

CHUNK_SIZES = [300, 500, 800]
TOP_KS = [3, 5, 8]
DEFAULT_TOPK = 5
NOT_FOUND = "Dokümanda bu bilgi bulunamadı."


def eval_settings(model: str, dim: int, chunk_size: int, schema: str):
    from app.config import Settings, get_settings

    base = get_settings()
    return Settings(
        **{**base.__dict__,
           "embedding_model": model, "embedding_dim": dim,
           "chunk_size": chunk_size, "db_schema": schema}
    )


def schema_name(model: str, chunk_size: int) -> str:
    safe = model.split("/")[-1].lower().replace("-", "_")
    return f"eval_{safe}_c{chunk_size}"


def ensure_schema(s) -> None:
    import psycopg

    admin = eval_settings(s.embedding_model, s.embedding_dim, s.chunk_size, "public")
    with psycopg.connect(admin.dsn, autocommit=True) as conn, conn.cursor() as cur:
        cur.execute(f'CREATE SCHEMA IF NOT EXISTS "{s.db_schema}"')


# --- Faz 1: ingest -----------------------------------------------------------
def phase_ingest() -> None:
    from app.db import init_schema
    from app.ingest import ingest_pdf

    models = [
        ("BAAI/bge-m3", 1024),
        ("paraphrase-multilingual-MiniLM-L12-v2", 384),
    ]
    for model, dim in models:
        for chunk_size in CHUNK_SIZES:
            schema = schema_name(model, chunk_size)
            s = eval_settings(model, dim, chunk_size, schema)
            ensure_schema(s)
            init_schema(s)
            print(f"[ingest] {schema}")
            for pdf in sorted((EVAL_DIR / "data").glob("*.pdf")):
                res = ingest_pdf(pdf, s)
                print(f"  {pdf.name}: {'skipped' if res.skipped else f'{res.chunk_count} chunk'}")


# --- Faz 2: retrieval --------------------------------------------------------
def retrieval_metrics(ranked_pages: list[int], expected: list[int], k: int) -> tuple[float, float]:
    """(Hit@k, MRR) — doğru sayfa bazlı."""
    hits = [p for p in ranked_pages[:k]]
    hit = 1.0 if any(p in expected for p in hits) else 0.0
    rr = 0.0
    for rank, p in enumerate(ranked_pages[:k], start=1):
        if p in expected:
            rr = 1.0 / rank
            break
    return hit, rr


def phase_retrieval() -> None:
    from app.retriever import search

    models = [
        ("BAAI/bge-m3", 1024),
        ("paraphrase-multilingual-MiniLM-L12-v2", 384),
    ]
    rows = []
    for model, dim in models:
        for chunk_size in CHUNK_SIZES:
            s = eval_settings(model, dim, chunk_size, schema_name(model, chunk_size))
            for top_k in TOP_KS:
                hit_sum, rr_sum, n = 0.0, 0.0, 0
                for q in QUESTIONS:
                    if q["type"] == "absent" or not q["expected_pages"]:
                        continue
                    hits = search(q["question"], top_k=top_k, settings=s)
                    pages = [h.page_number for h in hits]
                    hit, rr = retrieval_metrics(pages, q["expected_pages"], top_k)
                    hit_sum += hit
                    rr_sum += rr
                    n += 1
                rows.append({
                    "model": model, "chunk_size": chunk_size, "top_k": top_k,
                    "hit_at_k": hit_sum / n, "mrr": rr_sum / n, "n_questions": n,
                })
                print(f"[retrieval] {model.split('/')[-1]} c{chunk_size} k{top_k}: "
                      f"Hit@k={rows[-1]['hit_at_k']:.3f} MRR={rows[-1]['mrr']:.3f}")
    write_csv("retrieval_results.csv", rows)


# --- Faz 3: cevaplar ---------------------------------------------------------
def rag_answer(question: str, s, top_k: int, llm: str) -> tuple[str, list[dict]]:
    from app.generator import generate
    from app.retriever import search

    hits = search(question, top_k=top_k, settings=s)
    result = generate(question, hits, model=llm, settings=s)
    srcs = [{"file": x.filename, "page": x.page_number, "score": x.score,
             "chunk": x.content[:200]} for x in result.sources]
    return result.answer, srcs


def no_rag_answer(question: str, llm: str) -> str:
    from app.generator import chat_stream

    messages = [
        {"role": "system", "content": "Kısa ve net cevap ver. Bilmediğin konuda tahmin yapma, bilmiyorsan bilmiyorum de."},
        {"role": "user", "content": question},
    ]
    return "".join(chat_stream(messages, model=llm)).strip()


def phase_answers(llm: str) -> None:
    from app.db import reset_pool

    model, dim = "BAAI/bge-m3", 1024
    rng = random.Random(42)

    # En iyi retrieval konfigürasyonunu kullan (retrieval fazından veya varsayılan)
    best_chunk, best_k = 500, DEFAULT_TOPK
    retrieval_csv = RESULTS_DIR / "retrieval_results.csv"
    if retrieval_csv.exists():
        rows = read_csv(retrieval_csv)
        best = max(rows, key=lambda r: r["mrr"])
        best_chunk, best_k = int(best["chunk_size"]), int(best["top_k"])

    s = eval_settings(model, dim, best_chunk, schema_name(model, best_chunk))
    rows = []
    for q in QUESTIONS:
        t0 = time.perf_counter()
        try:
            if q["type"] == "absent":
                answer, srcs = rag_answer(q["question"], s, best_k, llm)
            else:
                answer, srcs = rag_answer(q["question"], s, best_k, llm)
            mode = "rag"
        except Exception as e:  # noqa: BLE001 — eval tek soru hatasıyla durmasın
            print(f"  RAG hatası {q['id']}: {e}")
            answer, srcs, mode = "", [], "rag"
        rag_latency = time.perf_counter() - t0
        rows.append({
            "llm": llm, "mode": mode, "question_id": q["id"], "question": q["question"],
            "type": q["type"], "answer": answer,
            "sources": json.dumps(srcs, ensure_ascii=False),
            "expected_pages": json.dumps(q["expected_pages"]),
            "latency_s": round(rag_latency, 3),
        })
        print(f"[answers] {q['id']} ({rag_latency:.1f}s)")
    write_csv(f"answers_{llm.replace(':', '_')}.csv", rows)

    # RAG'siz baseline
    rows = []
    for q in QUESTIONS:
        t0 = time.perf_counter()
        try:
            answer = no_rag_answer(q["question"], llm)
        except Exception as e:  # noqa: BLE001
            print(f"  baseline hatası {q['id']}: {e}")
            answer = ""
        rows.append({
            "llm": llm, "mode": "no_rag", "question_id": q["id"], "question": q["question"],
            "type": q["type"], "answer": answer, "sources": "[]",
            "expected_pages": json.dumps(q["expected_pages"]),
            "latency_s": round(time.perf_counter() - t0, 3),
        })
        print(f"[baseline] {q['id']}")
    write_csv(f"answers_{llm.replace(':', '_')}_norag.csv", rows)
    reset_pool()


# --- Faz 4: judge ------------------------------------------------------------
JUDGE_RUBRIC = """Sen bir cevap değerlendirme uzmanısın. Soru, referans cevap ve aday cevap verilecek.
Aday cevabı şu ölçeğe göre puanla:
2 = Referans cevapla uyumlu, doğru ve eksiksiz.
1 = Kısmen doğru: konu doğru ama eksik, belirsiz veya fazla genel.
0 = Yanlış, konu dışı veya uydurma.
Sadece tek bir sayı (0, 1 veya 2) yaz."""


def judge_score(question: str, reference: str, candidate: str, judge_model: str) -> int | None:
    from app.generator import chat_stream

    user = f"SORU: {question}\nREFERANS CEVAP: {reference or '(referans yok)'}\nADAY CEVAP: {candidate}"
    out = "".join(chat_stream(
        [{"role": "system", "content": JUDGE_RUBRIC}, {"role": "user", "content": user}],
        model=judge_model,
    )).strip()
    for ch in out:
        if ch in "012":
            return int(ch)
    return None


def phase_answers_judge(llm: str, judge_model: str) -> None:
    path = RESULTS_DIR / f"answers_{llm.replace(':', '_')}.csv"
    rows = read_csv(path)
    for row in rows:
        q = next(q for q in QUESTIONS if q["id"] == row["question_id"])
        ref = q["expected_answer"]
        # Referansı olmayan absent sorular için halüsinasyon tespiti: judge'a
        # "bu cevap uydurma mı?" kontrolü yerine referans boş → 0-2 skalası kullanılamaz;
        # absent sorularda cevap NOT_FOUND içeriyorsa 2, içerik üretmişse 0 ver.
        if q["type"] == "absent":
            row["judge_score"] = 2 if NOT_FOUND in row["answer"] else 0
        else:
            row["judge_score"] = judge_score(q["question"], ref, row["answer"], judge_model)
        print(f"[judge] {row['question_id']}: {row['judge_score']}")
    write_csv(f"judged_{llm.replace(':', '_')}.csv", rows)

    norag_path = RESULTS_DIR / f"answers_{llm.replace(':', '_')}_norag.csv"
    if norag_path.exists():
        rows = read_csv(norag_path)
        for row in rows:
            q = next(q for q in QUESTIONS if q["id"] == row["question_id"])
            if q["type"] == "absent":
                row["judge_score"] = 2 if "bilmiyorum" in row["answer"].lower() else 0
            else:
                row["judge_score"] = judge_score(q["question"], ref if False else q["expected_answer"], row["answer"], judge_model)
            print(f"[judge-baseline] {row['question_id']}: {row['judge_score']}")
        write_csv(f"judged_{llm.replace(':', '_')}_norag.csv", rows)


# --- CSV yardımcıları --------------------------------------------------------
def write_csv(name: str, rows: list[dict]) -> None:
    import csv

    RESULTS_DIR.mkdir(exist_ok=True)
    if not rows:
        return
    path = RESULTS_DIR / name
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"yazıldı: {path}")


def read_csv(path: Path) -> list[dict]:
    import csv

    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main() -> None:
    parser = argparse.ArgumentParser(description="Notasor değerlendirme")
    parser.add_argument("--phase", default="all",
                        choices=["ingest", "retrieval", "answers", "judge", "all"])
    parser.add_argument("--llm", default=None, help="Cevap üretim modeli")
    parser.add_argument("--judge", default="llama3.1:8b", help="Judge modeli")
    args = parser.parse_args()

    from app.config import get_settings

    llm = args.llm or get_settings().llm_model

    if args.phase in ("ingest", "all"):
        phase_ingest()
    if args.phase in ("retrieval", "all"):
        phase_retrieval()
    if args.phase in ("answers", "all"):
        phase_answers(llm)
    if args.phase in ("judge", "all"):
        phase_answers_judge(llm, args.judge)


if __name__ == "__main__":
    main()
