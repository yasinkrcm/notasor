"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  deleteDocument, deleteSession, fetchDocuments, fetchMessages,
  fetchSessions, sendChat, uploadPdfs,
  type DocumentInfo, type Message, type Session, type SourceRef,
} from "./lib/api";

interface AssistantDraft {
  content: string;
  sources: SourceRef[];
  error?: string;
}

export default function Home() {
  // Sohbet durumu
  const [sessions, setSessions] = useState<Session[]>([]);
  const [activeSession, setActiveSession] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [draft, setDraft] = useState<AssistantDraft | null>(null);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);

  // Kenar çubuğu durumu
  const [documents, setDocuments] = useState<DocumentInfo[]>([]);
  const [selectedDocs, setSelectedDocs] = useState<number[]>([]);
  const [topK, setTopK] = useState(5);
  const [model, setModel] = useState("qwen2.5:7b");
  const [uploadStatus, setUploadStatus] = useState("");
  const [health, setHealth] = useState<{ db: boolean; ollama: boolean } | null>(null);

  const bottomRef = useRef<HTMLDivElement>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  const refreshSessions = useCallback(() => { fetchSessions().then(setSessions).catch(() => {}); }, []);
  const refreshDocuments = useCallback(() => { fetchDocuments().then(setDocuments).catch(() => {}); }, []);

  useEffect(() => {
    refreshSessions();
    refreshDocuments();
    fetch("/api/health").then((r) => r.json()).then(setHealth).catch(() => {});
  }, [refreshSessions, refreshDocuments]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, draft]);

  async function openSession(id: string) {
    setActiveSession(id);
    setDraft(null);
    const msgs = await fetchMessages(id);
    setMessages(msgs.map((m) => ({ role: m.role, content: m.content, sources: m.sources })));
  }

  function newChat() {
    setActiveSession(null);
    setMessages([]);
    setDraft(null);
  }

  async function removeSession(id: string) {
    await deleteSession(id);
    if (activeSession === id) newChat();
    refreshSessions();
  }

  async function ask(question: string) {
    if (!question.trim() || busy) return;
    setBusy(true);
    setInput("");
    setMessages((m) => [...m, { role: "user", content: question }]);
    setDraft({ content: "", sources: [] });

    // Aynı draft nesnesi üzerinde birikimli güncelleme
    const localDraft: AssistantDraft = { content: "", sources: [] };
    try {
      await sendChat({
        sessionId: activeSession,
        question,
        topK,
        model,
        documentIds: selectedDocs,
        onSession: (id) => setActiveSession(id),
        onSources: (sources) => { localDraft.sources = sources; setDraft({ ...localDraft }); },
        onToken: (text) => { localDraft.content += text; setDraft({ ...localDraft }); },
        onError: (message) => { localDraft.error = message; setDraft({ ...localDraft }); },
      });
      // Stream bitti: kalıcı mesajı ekle
      setMessages((m) => [...m, {
        role: "assistant",
        content: localDraft.content || "Dokümanda bu bilgi bulunamadı.",
        sources: localDraft.sources,
      }]);
    } catch (e) {
      setMessages((m) => [...m, {
        role: "assistant",
        content: `Hata: ${e instanceof Error ? e.message : "bilinmeyen"}`,
      }]);
    } finally {
      setDraft(null);
      setBusy(false);
      refreshSessions();
    }
  }

  async function handleUpload(files: FileList | null) {
    if (!files || !files.length) return;
    setUploadStatus("Yükleniyor ve indeksleniyor...");
    try {
      const results = await uploadPdfs(files);
      setUploadStatus(results
        .map((r) => r.error ? `❌ ${r.filename}: ${r.error}`
          : r.skipped ? `↩️ ${r.filename} zaten yüklü`
          : `✅ ${r.filename}: ${r.chunk_count} chunk`)
        .join(" · "));
      refreshDocuments();
    } catch {
      setUploadStatus("Yükleme hatası");
    } finally {
      if (fileRef.current) fileRef.current.value = "";
    }
  }

  async function removeDocument(id: number) {
    await deleteDocument(id);
    setSelectedDocs((d) => d.filter((x) => x !== id));
    refreshDocuments();
  }

  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="brand">📄 NotaSor</div>
        <div className="health">
          DB {health?.db ? "✓" : "✗"} · Ollama {health?.ollama ? "✓" : "✗"}
        </div>

        <button className="primary-btn" onClick={newChat}>+ Yeni Sohbet</button>

        <h3>Sohbetler</h3>
        <ul className="session-list">
          {sessions.length === 0 && <li className="muted">Henüz sohbet yok</li>}
          {sessions.map((s) => (
            <li key={s.id} className={s.id === activeSession ? "active" : ""}>
              <button className="session-btn" onClick={() => openSession(s.id)}>
                {s.title || "Sohbet"}
              </button>
              <button className="icon-btn" title="Sil" onClick={() => removeSession(s.id)}>🗑</button>
            </li>
          ))}
        </ul>

        <h3>Belge Yükle</h3>
        <input ref={fileRef} type="file" accept="application/pdf" multiple
               onChange={(e) => handleUpload(e.target.files)} />
        {uploadStatus && <div className="muted small">{uploadStatus}</div>}

        <h3>Belgeler ({documents.length})</h3>
        <ul className="doc-list">
          {documents.length === 0 && <li className="muted">Henüz belge yok</li>}
          {documents.map((d) => (
            <li key={d.id}>
              <label className="doc-label">
                <input type="checkbox" checked={selectedDocs.includes(d.id)}
                       onChange={(e) => setSelectedDocs((prev) =>
                         e.target.checked ? [...prev, d.id] : prev.filter((x) => x !== d.id))} />
                <span className="doc-name" title={d.filename}>{d.filename}</span>
                <span className="muted small">{d.chunk_count}c</span>
              </label>
              <button className="icon-btn" title="Sil" onClick={() => removeDocument(d.id)}>🗑</button>
            </li>
          ))}
        </ul>
        {selectedDocs.length > 0 && (
          <div className="muted small">Filtre: {selectedDocs.length} belge seçili</div>
        )}

        <h3>Ayarlar</h3>
        <label className="setting">
          Top K: {topK}
          <input type="range" min={1} max={15} value={topK}
                 onChange={(e) => setTopK(Number(e.target.value))} />
        </label>
        <label className="setting">
          Model
          <select value={model} onChange={(e) => setModel(e.target.value)}>
            <option value="qwen2.5:7b">qwen2.5:7b</option>
            <option value="llama3.1:8b">llama3.1:8b</option>
          </select>
        </label>
      </aside>

      <main className="chat">
        <div className="messages">
          {messages.length === 0 && !draft && (
            <div className="empty">
              <h1>NotaSor</h1>
              <p>PDF yükleyin, sorun — cevabın kaynaklarını görün.</p>
            </div>
          )}
          {messages.map((m, i) => (
            <div key={i} className={`msg ${m.role}`}>
              <div className="bubble">
                {m.content}
                {m.role === "assistant" && m.sources && m.sources.length > 0 && (
                  <details className="sources">
                    <summary>📚 Kaynaklar ({m.sources.length})</summary>
                    {m.sources.map((s, j) => (
                      <div key={j} className="source">
                        <div className="source-head">
                          [Dosya: {s.filename} | Sayfa: {s.page}] — skor: {s.score.toFixed(3)}
                        </div>
                        <blockquote>{s.content.slice(0, 300)}{s.content.length > 300 ? "..." : ""}</blockquote>
                      </div>
                    ))}
                  </details>
                )}
              </div>
            </div>
          ))}
          {draft && (
            <div className="msg assistant">
              <div className="bubble">
                {draft.content || <span className="muted">Düşünüyor...</span>}
                {draft.error && <div className="error">{draft.error}</div>}
                {draft.sources.length > 0 && (
                  <details className="sources">
                    <summary>📚 Kaynaklar ({draft.sources.length})</summary>
                    {draft.sources.map((s, j) => (
                      <div key={j} className="source">
                        <div className="source-head">
                          [Dosya: {s.filename} | Sayfa: {s.page}] — skor: {s.score.toFixed(3)}
                        </div>
                        <blockquote>{s.content.slice(0, 300)}{s.content.length > 300 ? "..." : ""}</blockquote>
                      </div>
                    ))}
                  </details>
                )}
              </div>
            </div>
          )}
          <div ref={bottomRef} />
        </div>
        <form className="composer" onSubmit={(e) => { e.preventDefault(); ask(input); }}>
          <input
            value={input}
            placeholder="Sorunuzu yazın..."
            onChange={(e) => setInput(e.target.value)}
            disabled={busy}
          />
          <button type="submit" disabled={busy || !input.trim()}>Gönder</button>
        </form>
      </main>
    </div>
  );
}
