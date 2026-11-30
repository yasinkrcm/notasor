"""Basit CLI: terminalden soru sor → cevap + kaynak sayfalar.

Kullanım:
    python cli.py "PDF'lerde hangi konular anlatılıyor?"
    python cli.py --doc-ids 1,3 "sorunuz"
"""

from __future__ import annotations

import argparse
import sys

from app.db import init_schema
from app.generator import GenerationResult, OllamaError, generate
from app.retriever import search


def print_result(result: GenerationResult) -> None:
    print("\n=== CEVAP ===")
    print(result.answer)
    if not result.sources:
        return
    print("\n=== KAYNAKLAR ===")
    for i, src in enumerate(result.sources, start=1):
        print(f"{i}. {src.header()} (skor: {src.score:.3f})")
        snippet = src.content[:200].replace("\n", " ")
        print(f"   {snippet}{'...' if len(src.content) > 200 else ''}")


def main() -> int:
    parser = argparse.ArgumentParser(description="NotaSor CLI — yerel RAG soru-cevap")
    parser.add_argument("question", help="Sorulacak soru")
    parser.add_argument("--doc-ids", default="", help="Sadece bu belge id'lerinde ara (örn: 1,3)")
    parser.add_argument("--top-k", type=int, default=None, help="Retrieval sonuç sayısı")
    parser.add_argument("--model", default=None, help="Ollama model adı")
    args = parser.parse_args()

    init_schema()
    doc_ids = [int(x) for x in args.doc_ids.split(",") if x.strip()] or None

    hits = search(args.question, top_k=args.top_k, document_ids=doc_ids)
    try:
        result = generate(args.question, hits, model=args.model)
    except OllamaError as e:
        print(f"HATA: {e}", file=sys.stderr)
        return 1
    print_result(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
