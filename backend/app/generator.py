"""Ollama LLM ile cevap üretimi: prompt oluşturma, streaming, kaynak listesi."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Iterator, Sequence

import requests

from app.config import Settings, get_settings
from app.retriever import SearchHit

NOT_FOUND_MESSAGE = "Dokümanda bu bilgi bulunamadı."

SYSTEM_PROMPT = (
    "Sen kullanıcının yüklediği dokümanlara dayalı soru-cevap asistanısın ve iki modda çalışırsın.\n"
    "1) Soru doküman konularıyla ilgiliyse ve bağlamda ilgili bilgi varsa: Yalnızca verilen "
    "bağlamdan cevap ver. Bağlamdaki bilgileri kendi bilgilerinle tamamlama; uydurma. Cevapta "
    "kullandığın her bilgi parçasının hemen ardından bağlam başlıklarındaki değerlerle birebir "
    "uyuşan bir kaynak etiketi ekle; ör: [Dosya: ders.pdf | Sayfa: 3].\n"
    "2) Bağlam boşsa, bağlamda sorunun cevabı yoksa ya da soru selamlama, teşekkür, sohbet gibi "
    "gündelik bir mesajsa: kendi bilgilerinle doğal ve normal bir cevap ver. 'Dokümanda "
    "bulunamadı' gibi mesaj verme ve bu modda hiçbir kaynak etiketi ekleme.\n"
    "Kaynak etiketi yalnızca bağlamda gerçekten var olan dosya/sayfa değerleriyle verilir; "
    "kendi uydurma kaynak belirtme. Cevabı Türkçe ver (soru başka dildeyse o dilde); kısa ve "
    "net, paragraf halinde."
)


CITATION_PATTERN = r"\[Dosya:\s*(.+?)\s*\|\s*Sayfa:\s*(\d+)\]"


def used_sources(answer: str, sources: Sequence[SourceRef]) -> list[SourceRef]:
    """Cevapta gerçekten atıf yapılan kaynakları döner (cevapta etiket arar)."""
    import re

    cited = {(f.strip(), int(p)) for f, p in re.findall(CITATION_PATTERN, answer)}
    if not cited:
        return []
    available = {(s.filename, s.page_number): s for s in sources}
    return [available[(f, p)] for f, p in cited if (f, p) in available]


@dataclass
class SourceRef:
    """Cevapta kullanılan tek bir kaynak chunk'ı."""

    filename: str
    page_number: int
    content: str
    score: float

    def header(self) -> str:
        return f"[Dosya: {self.filename} | Sayfa: {self.page_number}]"


@dataclass
class GenerationResult:
    """Cevap + yapısal kaynak listesi."""

    answer: str
    sources: list[SourceRef]


class OllamaError(Exception):
    """Ollama bağlantı/model hataları için anlaşılır sarmalayıcı."""


def build_context(sources: Sequence[SearchHit]) -> str:
    """Chunk'ları ``[Dosya: x.pdf | Sayfa: n]`` başlıklı bağlam bloğuna çevirir."""
    blocks = [
        f"{SourceRef(h.filename, h.page_number, h.content, h.score).header()}\n{h.content}"
        for h in sources
    ]
    return "\n\n".join(blocks)


def build_user_prompt(question: str, sources: Sequence[SearchHit]) -> str:
    """Soru + bağlamdan kullanıcı promptu oluşturur."""
    context = build_context(sources) if sources else "(bağlam boş)"
    return f"BAĞLAM:\n{context}\n\nSORU: {question}\n\nCEVAP:"


def chat_stream(
    messages: list[dict],
    model: str | None = None,
    settings: Settings | None = None,
) -> Iterator[str]:
    """Ollama ``/api/chat``'e stream isteği atar; token parçalarını verir."""
    s = settings or get_settings()
    url = f"{s.ollama_base_url.rstrip('/')}/api/chat"
    payload = {
        "model": model or s.llm_model,
        "messages": messages,
        "stream": True,
        "options": {"temperature": s.llm_temperature},
    }
    try:
        resp = requests.post(url, json=payload, stream=True, timeout=120)
    except requests.ConnectionError as e:
        raise OllamaError(
            f"Ollama'ya bağlanılamadı ({url}). Ollama çalışıyor mu? "
            "Başlatmak için: 'ollama serve' veya uygulama."
        ) from e
    if resp.status_code == 404:
        raise OllamaError(
            f"Model bulunamadı: '{payload['model']}'. İndirmek için: "
            f"'ollama pull {payload['model']}'"
        )
    if resp.status_code != 200:
        raise OllamaError(f"Ollama hatası (HTTP {resp.status_code}): {resp.text[:300]}")

    try:
        for line in resp.iter_lines():
            if not line:
                continue
            event = json.loads(line)
            if "error" in event:
                raise OllamaError(f"Ollama hatası: {event['error']}")
            piece = event.get("message", {}).get("content", "")
            if piece:
                yield piece
            if event.get("done"):
                break
    finally:
        resp.close()


def generate(
    question: str,
    sources: Sequence[SearchHit],
    model: str | None = None,
    settings: Settings | None = None,
) -> GenerationResult:
    """RAG cevabını üretir (streaming, tam metin toplanmış olarak döner)."""
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": build_user_prompt(question, sources)},
    ]
    parts = list(chat_stream(messages, model=model, settings=settings))
    answer = "".join(parts).strip()
    source_refs = [
        SourceRef(h.filename, h.page_number, h.content, h.score) for h in sources
    ]
    return GenerationResult(answer=answer, sources=source_refs)


REWRITE_SYSTEM_PROMPT = (
    "Sen bir soru yeniden yazma asistanısın. Verilen sohbet geçmişine göre "
    "kullanıcının son sorusunu, bağlamdan bağımsız tek başına anlamlı bir "
    "soruya dönüştür. Sadece yeniden yazılmış soruyu yaz, başka hiçbir şey yazma. "
    "Zamirleri ('o', 'bu', 'onun') geçmişteki varlıklarla değiştir."
)


def rewrite_question(
    question: str,
    history: Sequence[dict],
    model: str | None = None,
    settings: Settings | None = None,
) -> str:
    """Takip sorusunu sohbet geçmişini kullanarak tek başına anlamlı soruya çevirir.

    Geçmiş boşsa veya LLM hatası olursa orijinal soru döner.
    """
    if not history:
        return question
    turns = [
        f"{m['role']}: {m['content'][:300]}"
        for m in history[-6:]  # son 3 tur yeterli
    ]
    messages = [
        {"role": "system", "content": REWRITE_SYSTEM_PROMPT},
        {"role": "user", "content": "\n".join(turns) + f"\n\nSON SORU: {question}\n\nYENİDEN YAZILMIŞ SORU:"},
    ]
    try:
        rewritten = "".join(chat_stream(messages, model=model, settings=settings)).strip()
        rewritten = rewritten.strip('"')
        return rewritten if rewritten else question
    except OllamaError:
        return question
