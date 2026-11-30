"""Değerlendirme sonuçlarından tablo ve grafik üretir.

Girdi: eval/results/ altındaki CSV'ler (run_eval.py çıktıları).
Çıktı: results_summary.md, heatmap.png, rag_vs_norag.png, metrics_summary.csv,
manual_review.csv, REPORT.md (kısa otomatik özet; yorum için elle düzenlenebilir).
"""

from __future__ import annotations

import csv
import json
import random
from pathlib import Path

RESULTS = Path(__file__).parent / "results"
CHUNK_SIZES = [300, 500, 800]
TOP_KS = [3, 5, 8]


def read_csv(name: str) -> list[dict]:
    path = RESULTS / name
    if not path.exists():
        return []
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_text(name: str, text: str) -> None:
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / name).write_text(text, encoding="utf-8")
    print(f"yazıldı: {RESULTS / name}")


def f(v: str | None) -> str:
    try:
        return f"{float(v):.3f}"
    except (TypeError, ValueError):
        return "-"


def make_heatmap() -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    all_rows = read_csv("retrieval_results.csv")
    if not all_rows:
        print("retrieval_results.csv yok; ısı haritası atlandı")
        return
    models = sorted({r["model"] for r in all_rows})
    for model in models:
        rows = {(int(r["chunk_size"]), int(r["top_k"])): r
                for r in all_rows if r["model"] == model}
        tag = model.split("/")[-1][:20]
        for metric, fname in [("hit_at_k", f"heatmap_hitk_{tag}.png"), ("mrr", f"heatmap_mrr_{tag}.png")]:
            grid = np.zeros((len(CHUNK_SIZES), len(TOP_KS)))
            for i, c in enumerate(CHUNK_SIZES):
                for j, k in enumerate(TOP_KS):
                    if (c, k) in rows:
                        grid[i, j] = float(rows[(c, k)][metric])
            fig, ax = plt.subplots(figsize=(6, 4.5))
            im = ax.imshow(grid, cmap="viridis", vmin=0, vmax=1, aspect="auto")
            ax.set_xticks(range(len(TOP_KS)), [f"k={k}" for k in TOP_KS])
            ax.set_yticks(range(len(CHUNK_SIZES)), [f"chunk={c}" for c in CHUNK_SIZES])
            for i in range(len(CHUNK_SIZES)):
                for j in range(len(TOP_KS)):
                    ax.text(j, i, f"{grid[i, j]:.2f}", ha="center", va="center", color="white")
            ax.set_title(f"Retrieval {metric.upper()} ({tag})")
            fig.colorbar(im, ax=ax)
            fig.tight_layout()
            fig.savefig(RESULTS / fname, dpi=120)
            plt.close(fig)
            print(f"grafiği üretildi: {fname}")


def make_rag_vs_norag(llm: str) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    rag = read_csv(f"judged_{llm.replace(':', '_')}.csv")
    norag = read_csv(f"judged_{llm.replace(':', '_')}_norag.csv")
    if not rag:
        print("judged CSV yok; RAG karşılaştırması atlandı")
        return

    def avg_score(rows, qtype=None):
        vals = [int(r["judge_score"]) for r in rows
                if r.get("judge_score") not in ("", None, "None") and (qtype is None or r["type"] == qtype)]
        return sum(vals) / len(vals) if vals else 0.0

    types = ["factual", "multi_step", "absent"]
    rag_vals = [avg_score(rag, t) for t in types]
    norag_vals = [avg_score(norag, t) for t in types] if norag else [0.0] * len(types)

    fig, ax = plt.subplots(figsize=(7, 4.5))
    x = range(len(types))
    w = 0.35
    ax.bar([i - w / 2 for i in x], rag_vals, w, label=f"RAG ({llm})")
    ax.bar([i + w / 2 for i in x], norag_vals, w, label=f"RAG'siz ({llm})")
    ax.set_xticks(list(x), ["Olgusal", "Çok adımlı", "Dokümanda olmayan"])
    ax.set_ylabel("Ortalama judge skoru (0-2)")
    ax.set_ylim(0, 2)
    ax.legend()
    ax.set_title("RAG'li vs RAG'siz cevap kalitesi")
    fig.tight_layout()
    fig.savefig(RESULTS / "rag_vs_norag.png", dpi=120)
    plt.close(fig)
    print("grafiği üretildi: rag_vs_norag.png")


def make_metrics_summary() -> None:
    rows = read_csv("retrieval_results.csv")
    if not rows:
        return
    write_text("metrics_summary.csv", None) if False else None
    with open(RESULTS / "metrics_summary.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    best = max(rows, key=lambda r: float(r["mrr"]))
    lines = [
        "# Özet Metrikler",
        "",
        "| model | chunk | top_k | Hit@k | MRR |",
        "|---|---|---|---|---|",
    ]
    for r in sorted(rows, key=lambda r: (r["model"], int(r["chunk_size"]), int(r["top_k"]))):
        lines.append(f"| {r['model'].split('/')[-1]} | {r['chunk_size']} | {r['top_k']} | {f(r['hit_at_k'])} | {f(r['mrr'])} |")
    best = max(rows, key=lambda r: float(r["mrr"]))
    lines += ["", f"En iyi: {best['model'].split('/')[-1]}, chunk={best['chunk_size']}, top_k={best['top_k']} (MRR={f(best['mrr'])})"]
    write_text("results_summary.md", "\n".join(lines))


def make_manual_review(llm: str, n: int = 15) -> None:
    rows = read_csv(f"judged_{llm.replace(':', '_')}.csv")
    if not rows:
        return
    rng = random.Random(42)
    sample = rng.sample(rows, min(n, len(rows)))
    out = [{k: r[k] for k in ("question_id", "type", "question", "answer", "sources", "judge_score")}
           for r in sample]
    with open(RESULTS / "manual_review.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
        w.writeheader()
        w.writerows(out)
    print(f"yazıldı: manual_review.csv ({len(out)} satır)")


def make_report(llm: str) -> None:
    rows = read_csv("retrieval_results.csv")
    rag = read_csv(f"judged_{llm.replace(':', '_')}.csv")
    norag = read_csv(f"judged_{llm.replace(':', '_')}_norag.csv")

    lines = ["# NotaSor Değerlendirme Raporu", ""]

    if rows:
        best = max(rows, key=lambda r: float(r["mrr"]))
        worst = min(rows, key=lambda r: float(r["mrr"]))
        lines += [
            "## Retrieval (Hit@k / MRR)",
            "",
            "| model | chunk | top_k | Hit@k | MRR |",
            "|---|---|---|---|---|",
        ]
        for r in sorted(rows, key=lambda r: (r["model"], int(r["chunk_size"]), int(r["top_k"]))):
            lines.append(f"| {r['model'].split('/')[-1]} | {r['chunk_size']} | {r['top_k']} | {f(r['hit_at_k'])} | {f(r['mrr'])} |")
        lines += [
            "",
            f"**En iyi konfigürasyon:** {best['model'].split('/')[-1]}, chunk={best['chunk_size']}, top_k={best['top_k']} "
            f"(Hit@k={f(best['hit_at_k'])}, MRR={f(best['mrr'])}).",
            f"En zayıf: {worst['model'].split('/')[-1]}, chunk={worst['chunk_size']}, top_k={worst['top_k']} (MRR={f(worst['mrr'])}).",
            "",
            "Yorum: küçük chunk'lar bağlamı daraltırken büyük chunk'lar tek sayfa içinde daha zengin",
            "bağlam taşır; ancak çok büyük chunk'lar soru ile alakasız içerik bindirip skoru düşürebilir.",
            "",
        ]

    def avg(rows_, qtype=None):
        vals = [int(r["judge_score"]) for r in rows_
                if r.get("judge_score") not in ("", None, "None") and (qtype is None or r["type"] == qtype)]
        return sum(vals) / len(vals) if vals else None

    if rag:
        rag_avg, norag_avg = avg(rag), avg(norag) if norag else None
        lines += [
            "## Cevap Kalitesi (LLM-as-judge, 0-2)",
            "",
            f"- RAG'li ortalama skor: {rag_avg:.2f}" if rag_avg is not None else "- RAG sonuç yok",
            f"- RAG'siz ortalama skor: {norag_avg:.2f}" if norag_avg is not None else "- Baseline sonuç yok",
        ]
        for t, label in [("factual", "Olgusal"), ("multi_step", "Çok adımlı"), ("absent", "Dokümanda olmayan")]:
            a = avg(rag, t)
            if a is not None:
                lines.append(f"- {label}: {a:.2f}")
        absent = [r for r in rag if r["type"] == "absent"]
        if absent:
            halluc = sum(1 for r in absent if int(r["judge_score"]) == 0) / len(absent)
            lines.append(f"- Halüsinasyon oranı (dokümanda olmayan sorularda uydurma cevap): %{halluc * 100:.0f}")
        lat = [float(r["latency_s"]) for r in rag if r.get("latency_s")]
        if lat:
            lines.append(f"- Ortalama gecikme (RAG'li, LLM dahil): {sum(lat) / len(lat):.1f} s/soru")
        lines += [
            "",
            "## Grafikler",
            "",
            "- `heatmap_hitk_*.png`, `heatmap_mrr_*.png`: konfigürasyon ısı haritaları (model bazlı)",
            "- `rag_vs_norag.png`: RAG'li vs RAG'siz karşılaştırma",
            "- `manual_review.csv`: manuel doğrulama için 15 örnek",
            "",
        ]

    write_text("REPORT.md", "\n".join(lines))


def main() -> None:
    import sys

    llm = sys.argv[1] if len(sys.argv) > 1 else "qwen2.5:7b"
    make_heatmap()
    make_metrics_summary()
    make_rag_vs_norag(llm)
    make_manual_review(llm)
    make_report(llm)


if __name__ == "__main__":
    main()
