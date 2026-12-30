"""Notasor FastAPI backend.

Çalıştırma (backend/ dizininden):
    uvicorn app.main:app --host 0.0.0.0 --port 8000

Uçlar:
    POST /api/upload           — çoklu PDF yükleme + ingest
    GET  /api/documents        — belge listesi
    DELETE /api/documents/{id} — belge silme
    POST /api/chat             — SSE streaming RAG cevabı + geçmişe kayıt
    GET  /api/sessions         — sohbet oturumları
    GET  /api/sessions/{id}    — oturum mesajları
    PATCH /api/sessions/{id}   — oturum başlığını güncelle
    DELETE /api/sessions/{id}  — oturum silme
    GET  /api/search?q=        — mesaj içeriğinde arama
    GET  /api/health           — DB + Ollama durumu
"""

from __future__ import annotations

import json
import os
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app import chat
from app.config import get_settings
from app.db import init_schema
from app.generator import NOT_FOUND_MESSAGE, OllamaError, SourceRef, build_user_prompt, chat_stream, rewrite_question, SYSTEM_PROMPT, used_sources
from app.ingest import delete_document, ingest_pdf, list_documents
from app.retriever import search

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_schema()
    chat.init_chat_schema()
    yield


app = FastAPI(title="NotaSor API", version="1.0.0", lifespan=lifespan)
# Kamuya açık dağıtımda CORS_ORIGINS env ile daraltın (örn: "https://notasor.example.com").
_allowed = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:3000,http://localhost:3100").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed or ["*"],
    allow_methods=["GET", "POST", "DELETE", "PATCH"],
    allow_headers=["*"],
)


# --- Modeller ----------------------------------------------------------------
class ChatRequest(BaseModel):
    session_id: str | None = None
    question: str = Field(min_length=1, max_length=2000)
    top_k: int | None = Field(default=None, ge=1, le=20)
    model: str | None = None
    document_ids: list[int] | None = None


# --- Belgeler ----------------------------------------------------------------
@app.post("/api/upload")
async def upload_pdfs(files: list[UploadFile] = File(...)):
    """PDF'leri ingest eder; aynı hash atlanır."""
    results = []
    for f in files:
        if not f.filename or not f.filename.lower().endswith(".pdf"):
            results.append({"filename": f.filename, "error": "Sadece PDF yükleyin"})
            continue
        tmp = Path(tempfile.gettempdir()) / f"notasor_{f.filename}"
        tmp.write_bytes(await f.read())
        try:
            res = ingest_pdf(tmp, settings)
            results.append({
                "filename": res.filename,
                "skipped": res.skipped,
                "document_id": res.document_id,
                "page_count": res.page_count,
                "chunk_count": res.chunk_count,
                "empty_pages": res.empty_pages,
            })
        except Exception as e:  # noqa: BLE001 — hata istemciye net dönsün
            results.append({"filename": f.filename, "error": str(e)})
        finally:
            tmp.unlink(missing_ok=True)
    return {"results": results}


@app.get("/api/documents")
def get_documents():
    return {"documents": list_documents(settings)}


@app.delete("/api/documents/{document_id}")
def remove_document(document_id: int):
    delete_document(document_id, settings)
    return {"deleted": document_id}


# --- Sohbet ------------------------------------------------------------------
def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@app.post("/api/chat")
async def chat_endpoint(req: ChatRequest):
    """SSE streaming RAG cevabı; mesajlar PostgreSQL'e kaydedilir.

    Olaylar: ``sources`` (retrieval sonrası), ``token`` (her parça), ``done`` (özet).
    """
    history = chat.get_messages(req.session_id, settings) if req.session_id else []
    if req.session_id and not history and not _session_exists(req.session_id):
        raise HTTPException(404, "Oturum bulunamadı")

    # Takip sorusuysa geçmişle yeniden yaz
    search_query = rewrite_question(req.question, history, model=req.model, settings=settings)
    doc_ids = req.document_ids or None
    top_k = req.top_k or settings.top_k
    hits = search(search_query, top_k=top_k, document_ids=doc_ids, settings=settings)

    # Alaka eşiği: ham cosine eşiğin altındaysa (örn. gündelik mesajlar) bağlam
    # verilmez, model normal sohbet cevabı üretir; kaynak listesi boş kalır.
    relevant_hits = [
        h for h in hits
        if h.vector_score is None or h.vector_score >= settings.min_relevance
    ]

    def stream():
        # Oturum garantile
        session_id = req.session_id
        if session_id is None:
            created = chat.create_session(req.question, settings)
            session_id = created["id"]
        chat.add_message(session_id, "user", req.question, settings=settings)

        yield _sse("session", {"session_id": session_id, "rewritten_question": search_query})

        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_user_prompt(search_query, relevant_hits)},
        ]
        answer_parts: list[str] = []
        try:
            for piece in chat_stream(messages, model=req.model, settings=settings):
                answer_parts.append(piece)
                yield _sse("token", {"text": piece})
        except OllamaError as e:
            yield _sse("error", {"message": str(e)})
            return

        answer = "".join(answer_parts).strip() or NOT_FOUND_MESSAGE
        # Kaynaklar yalnızca cevapta gerçekten atıf yapılanlardan oluşur; gündelik
        # cevaplarda atıf yoktur, kaynak listesi boş kalır.
        used = used_sources(answer, [SourceRef(h.filename, h.page_number, h.content, h.score) for h in relevant_hits])
        source_list = [
            {"filename": s.filename, "page": s.page_number,
             "score": round(s.score, 4), "content": s.content}
            for s in used
        ]
        yield _sse("sources", {"sources": source_list})
        chat.add_message(session_id, "assistant", answer, sources=source_list, settings=settings)
        yield _sse("done", {"answer": answer, "sources": source_list})

    return StreamingResponse(
        stream(), media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


def _session_exists(session_id: str) -> bool:
    from app.db import get_connection

    with get_connection(settings) as conn, conn.cursor() as cur:
        cur.execute("SELECT 1 FROM chat_sessions WHERE id = %s", (session_id,))
        return cur.fetchone() is not None


@app.get("/api/sessions")
def get_sessions():
    return {"sessions": chat.list_sessions(settings)}


@app.get("/api/sessions/{session_id}")
def get_session_messages(session_id: str):
    if not _session_exists(session_id):
        raise HTTPException(404, "Oturum bulunamadı")
    return {"messages": chat.get_messages(session_id, settings)}


@app.delete("/api/sessions/{session_id}")
def remove_session(session_id: str):
    chat.delete_session(session_id, settings)
    return {"deleted": session_id}


class RenameRequest(BaseModel):
    title: str = Field(min_length=1, max_length=80)


@app.patch("/api/sessions/{session_id}")
def update_session(session_id: str, req: RenameRequest):
    if not _session_exists(session_id):
        raise HTTPException(404, "Oturum bulunamadı")
    return chat.rename_session(session_id, req.title, settings)


@app.get("/api/search")
def search_chat(query: str = Query(alias="q", min_length=1)):
    """Mesaj içeriğinde arar; oturum, rol ve içerik parçası döndürür."""
    from app.db import get_connection

    term = f"%{query}%"
    with get_connection(settings) as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT m.session_id::text, s.title, m.role, m.content, m.created_at
            FROM chat_messages m
            JOIN chat_sessions s ON s.id = m.session_id
            WHERE m.content ILIKE %s
            ORDER BY m.created_at DESC
            LIMIT 20
            """,
            (term,),
        )
        rows = cur.fetchall()
    return {
        "results": [
            {"session_id": r[0], "session_title": r[1], "role": r[2],
             "content": r[3], "created_at": r[4].isoformat()}
            for r in rows
        ]
    }


@app.get("/api/health")
def health():
    from app.db import get_connection

    db_ok = False
    with get_connection(settings) as conn, conn.cursor() as cur:
        cur.execute("SELECT 1")
        db_ok = cur.fetchone() is not None
    import requests as http

    try:
        http.get(f"{settings.ollama_base_url}/api/tags", timeout=3)
        ollama_ok = True
    except Exception:
        ollama_ok = False
    return {"db": db_ok, "ollama": ollama_ok}
