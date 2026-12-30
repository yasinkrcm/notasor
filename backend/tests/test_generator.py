"""Generator testleri: prompt formatı, kaynak başlıkları, bulunamadı davranışı (mock)."""

from __future__ import annotations

from unittest.mock import patch

from app.generator import NOT_FOUND_MESSAGE, SYSTEM_PROMPT, GenerationResult, build_context, build_user_prompt, generate, used_sources
from app.retriever import SearchHit


def make_hits() -> list[SearchHit]:
    return [
        SearchHit(document_id=1, filename="ders.pdf", page_number=3,
                  chunk_index=0, content="Osmanli 1299'da kuruldu.", score=0.91),
        SearchHit(document_id=1, filename="ders.pdf", page_number=4,
                  chunk_index=2, content="Bursa ilk baskentti.", score=0.84),
    ]


class TestPrompt:
    def test_system_prompt_rules(self):
        assert "yalnızca" in SYSTEM_PROMPT.lower()
        assert "Türkçe" in SYSTEM_PROMPT
        # Gündelik mesajlar için normal sohbet modu talimatı
        assert "gündelik" in SYSTEM_PROMPT
        assert "bulunamadı" in SYSTEM_PROMPT  # bu modda bulunamadı mesajı verme talimatı

    def test_context_has_file_page_headers(self):
        ctx = build_context(make_hits())
        assert "[Dosya: ders.pdf | Sayfa: 3]" in ctx
        assert "[Dosya: ders.pdf | Sayfa: 4]" in ctx
        assert "Osmanli 1299'da kuruldu." in ctx

    def test_user_prompt_contains_question_and_context(self):
        prompt = build_user_prompt("Osmanlı ne zaman kuruldu?", make_hits())
        assert "SORU: Osmanlı ne zaman kuruldu?" in prompt
        assert "BAĞLAM:" in prompt
        assert "Sayfa: 3" in prompt

    def test_empty_sources_empty_context(self):
        prompt = build_user_prompt("Soru", [])
        assert "(bağlam boş)" in prompt


class TestGenerate:
    def test_generate_collects_stream(self, test_settings):
        fake = iter(["Osmanli ", "1299", "'da kuruldu."])
        with patch("app.generator.chat_stream", return_value=fake):
            result = generate("Osmanlı ne zaman kuruldu?", make_hits(), settings=test_settings)
        assert isinstance(result, GenerationResult)
        assert result.answer == "Osmanli 1299'da kuruldu."
        assert len(result.sources) == 2
        assert result.sources[0].page_number == 3

    def test_sources_are_structural(self, test_settings):
        with patch("app.generator.chat_stream", return_value=iter(["cevap"])):
            result = generate("soru", make_hits(), settings=test_settings)
        src = result.sources[0]
        assert src.filename == "ders.pdf"
        assert src.score == 0.91
        assert "1299" in src.content


class TestUsedSources:
    def test_cited_sources_extracted(self):
        hits = [type("S", (), {"filename": f, "page_number": p, "content": "c", "score": 0.9})()
                for f, p in [("ders.pdf", 3), ("ders.pdf", 4)]]
        answer = "Osmanli 1299'da kuruldu. [Dosya: ders.pdf | Sayfa: 3]"
        used = used_sources(answer, hits)
        assert len(used) == 1
        assert used[0].page_number == 3

    def test_no_citation_returns_empty(self):
        hits = [type("S", (), {"filename": "ders.pdf", "page_number": 3, "content": "c", "score": 0.9})()]
        assert used_sources("Selam! Nasıl yardımcı olabilirim?", hits) == []

    def test_hallucinated_citation_filtered(self):
        hits = [type("S", (), {"filename": "ders.pdf", "page_number": 3, "content": "c", "score": 0.9})()]
        answer = "x [Dosya: baska.pdf | Sayfa: 9]"
        assert used_sources(answer, hits) == []
