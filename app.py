"""NotaSor — yerel RAG soru-cevap arayüzü (Streamlit).

Çalıştırma: streamlit run app.py
"""

from __future__ import annotations

import streamlit as st

from config import get_settings
from db import get_connection, init_schema
from generator import SYSTEM_PROMPT, OllamaError, build_user_prompt, chat_stream, generate
from ingest import delete_document, ingest_pdf, list_documents
from retriever import search

st.set_page_config(page_title="NotaSor", page_icon="📄", layout="wide")
settings = get_settings()

# --- Session state -----------------------------------------------------------
if "messages" not in st.session_state:
    st.session_state.messages = []  # {role, content, sources?}


@st.cache_resource
def load_embedder():
    """Embedding modelini bir kez yükle."""
    from embeddings import get_encoder_from_settings

    return get_encoder_from_settings(settings)


@st.cache_data(ttl=5)
def cached_documents():
    return list_documents()


def refresh_docs():
    cached_documents.clear()


# --- Kenar çubuğu ------------------------------------------------------------
with st.sidebar:
    st.title("📄 NotaSor")
    st.caption("Yerel RAG: PDF'lerinize soru sorun, cevap kaynak sayfasıyla gelir.")

    st.header("Belge Yükle")
    uploads = st.file_uploader("PDF dosyaları (çoklu)", type=["pdf"], accept_multiple_files=True)
    if uploads and st.button("Yükle ve İndeksle", type="primary", use_container_width=True):
        load_embedder()
        init_schema()
        progress = st.progress(0.0, text="Hazırlanıyor...")
        for i, up in enumerate(uploads):
            with progress.container():
                st.write(f"**{up.name}** işleniyor...")
                import tempfile
                from pathlib import Path

                tmp = Path(tempfile.gettempdir()) / up.name
                tmp.write_bytes(up.getbuffer())
                status = st.empty()

                def cb(label: str, done: int, total: int) -> None:
                    if label == "skipped":
                        status.info(f"↩️ {up.name} zaten yüklü — atlandı.")
                    elif label == "embedding" and total:
                        progress.progress(min(0.5 + 0.5 * done / max(total, 1), 1.0),
                                          text=f"{up.name}: embedding {done}/{total}")
                    elif label == "chunk":
                        status.success(f"✅ {up.name}: chunk'lar hazır ({total})")

                try:
                    res = ingest_pdf(tmp, settings, progress=cb)
                    if res.skipped:
                        status.info(f"↩️ {up.name} zaten yüklü — atlandı.")
                    else:
                        status.success(
                            f"✅ {up.name}: {res.page_count} sayfa, {res.chunk_count} chunk."
                            + (f" Boş sayfalar: {res.empty_pages}" if res.empty_pages else "")
                        )
                except Exception as e:  # noqa: BLE001 — arayüzde her hata gösterilmeli
                    status.error(f"❌ {up.name}: {e}")
                finally:
                    tmp.unlink(missing_ok=True)
        refresh_docs()
        st.rerun()

    st.divider()
    docs = cached_documents()
    st.header("Yüklü Belgeler")
    if not docs:
        st.caption("Henüz belge yok.")
    for d in docs:
        cols = st.columns([4, 1])
        cols[0].markdown(f"**{d['filename']}**\n\n{d['page_count']} sayfa · {d['chunk_count']} chunk")
        if cols[1].button("🗑", key=f"del_{d['id']}", help=f"{d['filename']} sil"):
            delete_document(d["id"], settings)
            refresh_docs()
            st.rerun()

    st.divider()
    st.header("Ayarlar")
    doc_options = {f"{d['id']} — {d['filename']}": d["id"] for d in docs}
    selected = st.multiselect(
        "Belge filtresi (boş = tümü)", list(doc_options.keys())
    )
    top_k = st.slider("Top K", 1, 10, settings.top_k)
    llm_model = st.text_input("Ollama model", value=settings.llm_model)
    if st.button("Sohbeti Temizle"):
        st.session_state.messages = []
        st.rerun()

# --- Sohbet akışı ------------------------------------------------------------
st.title("NotaSor")
st.caption("PDF yükle → sor → cevabın kaynaklarını gör.")

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg.get("sources"):
            with st.expander("📚 Kaynaklar"):
                for i, src in enumerate(msg["sources"], start=1):
                    st.markdown(
                        f"**{i}. [Dosya: {src['filename']} | Sayfa: {src['page']}]** "
                        f"— skor: {src['score']:.3f}"
                    )
                    st.markdown(f"> {src['content'][:400]}{'...' if len(src['content']) > 400 else ''}")

if question := st.chat_input("Sorunuzu yazın..."):
    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        try:
            load_embedder()
            init_schema()
            doc_ids = [doc_options[s] for s in selected] if selected else None
            hits = search(question, top_k=top_k, document_ids=doc_ids)
            messages = [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": build_user_prompt(question, hits)},
            ]

            def token_stream():
                yield from chat_stream(messages, model=llm_model, settings=settings)

            answer = st.write_stream(token_stream())
            if not answer.strip():
                answer = "Dokümanda bu bilgi bulunamadı."

            source_list = [
                {"filename": h.filename, "page": h.page_number,
                 "score": h.score, "content": h.content}
                for h in hits
            ]
            with st.expander("📚 Kaynaklar", expanded=bool(hits)):
                if not hits:
                    st.caption("İlgili chunk bulunamadı.")
                for i, src in enumerate(source_list, start=1):
                    st.markdown(
                        f"**{i}. [Dosya: {src['filename']} | Sayfa: {src['page']}]** "
                        f"— skor: {src['score']:.3f}"
                    )
                    st.markdown(f"> {src['content'][:400]}{'...' if len(src['content']) > 400 else ''}")

            st.session_state.messages.append({"role": "user", "content": question})
            st.session_state.messages.append({
                "role": "assistant", "content": answer, "sources": source_list,
            })
        except OllamaError as e:
            st.error(f"⚠️ {e}")
