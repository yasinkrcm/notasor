"use client";

import { memo, useCallback, useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import {
  deleteDocument, deleteSession, fetchDocuments, fetchMessages,
  fetchSessions, renameSession, searchChat, sendChat, uploadPdfs,
  type DocumentInfo, type Message, type SearchResult, type Session, type SourceRef,
} from "./lib/api";

/* --- SVG ikonlar (emoji yok) --- */
const ICONS: Record<string, string[]> = {
  plus: ["M5 12h14", "M12 5v14"],
  chat: ["M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"],
  trash: ["M3 6h18", "M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2", "M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"],
  upload: ["M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4", "M17 8l-5-5-5 5", "M12 3v12"],
  send: ["M22 2 11 13", "m22 2-7 20-4-9-9-4z"],
  stop: ["M6 6h12v12H6z"],
  book: ["M4 19.5A2.5 2.5 0 0 1 6.5 17H20", "M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"],
  file: ["M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z", "M14 2v6h6"],
  menu: ["M3 12h18", "M3 6h18", "M3 18h18"],
  source: ["M16 3h3a1 1 0 0 1 1 1v16a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h3", "M8 7h8", "M8 11h8", "M8 15h5"],
  pencil: ["M17 3a2.85 2.85 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5z"],
  copy: ["M20 9h-9a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h9a2 2 0 0 0 2-2v-9a2 2 0 0 0-2-2z", "M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"],
  refresh: ["M21 12a9 9 0 1 1-9-9c2.52 0 4.93 1 6.74 2.74L21 8", "M21 3v5h-5"],
  download: ["M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4", "M7 10l5 5 5-5", "M12 15V3"],
  search: ["M11 3a8 8 0 1 0 0 16 8 8 0 0 0 0-16z", "m21 21-4.35-4.35"],
};

function Icon({ name, size = 16, className }: { name: string; size?: number; className?: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor"
         strokeWidth={2} strokeLinecap="round" strokeLinejoin="round"
         className={className} aria-hidden="true">
      {ICONS[name].map((d, i) => <path key={i} d={d} />)}
    </svg>
  );
}

interface AssistantDraft {
  content: string;
  sources: SourceRef[];
  error?: string;
}

const SUGGESTIONS = [
  "Belgelerdeki konuları özetle",
  "Notlarımdan çalışma soruları hazırla",
  "Son yüklediğim PDF'i anlat",
];

function StatusDot({ ok }: { ok: boolean }) {
  return <span className={`dot ${ok ? "ok" : "err"}`} />;
}

function SourcesList({ sources }: { sources: SourceRef[] }) {
  return (
    <details className="sources">
      <summary><Icon name="source" size={14} /> Kaynaklar ({sources.length})</summary>
      {sources.map((s, j) => (
        <div key={j} className="source">
          <div className="source-head">
            <Icon name="file" size={13} className="source-file-icon" />
            <span className="source-name" title={s.filename}>{s.filename}</span>
            <span className="source-page">s. {s.page}</span>
            <span className="source-score">skor {s.score.toFixed(3)}</span>
          </div>
          <blockquote>{s.content.slice(0, 300)}{s.content.length > 300 ? "…" : ""}</blockquote>
        </div>
      ))}
    </details>
  );
}

const Markdown = memo(function Markdown({ children }: { children: string }) {
  return (
    <div className="md">
      <ReactMarkdown remarkPlugins={[remarkGfm]}>{children}</ReactMarkdown>
    </div>
  );
});

function MsgActions({ content, createdAt, canRegenerate, onRegenerate }: {
  content: string; createdAt?: string; canRegenerate: boolean; onRegenerate: () => void;
}) {
  const [copied, setCopied] = useState(false);
  async function copy() {
    try {
      await navigator.clipboard.writeText(content);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch { /* pano erişilemedi */ }
  }
  return (
    <div className="msg-actions">
      {createdAt && (
        <span className="msg-time" title={new Date(createdAt).toLocaleString("tr-TR")}>
          {new Date(createdAt).toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" })}
        </span>
      )}
      <button className="icon-btn" onClick={copy} title={copied ? "Kopyalandı" : "Kopyala"} aria-label="Cevabı kopyala">
        {copied ? <span className="copied-note">Kopyalandı</span> : <Icon name="copy" size={13} />}
      </button>
      {canRegenerate && (
        <button className="icon-btn" onClick={onRegenerate} title="Yeniden üret" aria-label="Cevabı yeniden üret">
          <Icon name="refresh" size={13} />
        </button>
      )}
    </div>
  );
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
  const [uploadStatus, setUploadStatus] = useState<string[]>([]);
  const [health, setHealth] = useState<{ db: boolean; ollama: boolean } | null>(null);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [dragOver, setDragOver] = useState(false);

  // Arama + yeniden adlandırma
  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState<SearchResult[]>([]);
  const [renamingId, setRenamingId] = useState<string | null>(null);
  const [renameValue, setRenameValue] = useState("");

  const bottomRef = useRef<HTMLDivElement>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const taRef = useRef<HTMLTextAreaElement>(null);
  const abortRef = useRef<AbortController | null>(null);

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

  // Composer yüksekliğini içeriğe göre ayarla
  useEffect(() => {
    const el = taRef.current;
    if (el) { el.style.height = "auto"; el.style.height = Math.min(el.scrollHeight, 160) + "px"; }
  }, [input]);

  // Escape mobil menüyü kapatır
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") setSidebarOpen(false); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  // Arama: 2+ karakterde mesaj içi arama (debounce)
  useEffect(() => {
    const q = searchQuery.trim();
    if (q.length < 2) { setSearchResults([]); return; }
    const t = setTimeout(() => {
      searchChat(q).then(setSearchResults).catch(() => setSearchResults([]));
    }, 250);
    return () => clearTimeout(t);
  }, [searchQuery]);

  async function openSession(id: string) {
    setActiveSession(id);
    setDraft(null);
    setSearchQuery("");
    setSidebarOpen(false);
    const msgs = await fetchMessages(id);
    setMessages(msgs.map((m) => ({ role: m.role, content: m.content, sources: m.sources, created_at: m.created_at })));
  }

  function newChat() {
    setActiveSession(null);
    setMessages([]);
    setDraft(null);
    setSearchQuery("");
    setSidebarOpen(false);
  }

  async function removeSession(id: string) {
    await deleteSession(id);
    if (activeSession === id) newChat();
    refreshSessions();
  }

  function startRename(id: string, current: string) {
    setRenamingId(id);
    setRenameValue(current);
  }

  async function commitRename() {
    if (!renamingId) return;
    const title = renameValue.trim();
    if (title) {
      await renameSession(renamingId, title);
      refreshSessions();
    }
    setRenamingId(null);
  }

  function stop() {
    abortRef.current?.abort();
  }

  async function ask(question: string, regenerate = false) {
    if (!question.trim() || busy) return;
    const controller = new AbortController();
    abortRef.current = controller;
    setBusy(true);
    setInput("");
    if (regenerate) {
      setMessages((m) => (m.length && m[m.length - 1].role === "assistant" ? m.slice(0, -1) : m));
    } else {
      setMessages((m) => [...m, { role: "user", content: question }]);
    }
    setDraft({ content: "", sources: [] });

    const localDraft: AssistantDraft = { content: "", sources: [] };
    try {
      await sendChat({
        sessionId: activeSession,
        question,
        topK,
        model,
        documentIds: selectedDocs,
        signal: controller.signal,
        onSession: (id) => setActiveSession(id),
        onSources: (sources) => { localDraft.sources = sources; setDraft({ ...localDraft }); },
        onToken: (text) => { localDraft.content += text; setDraft({ ...localDraft }); },
        onError: (message) => { localDraft.error = message; setDraft({ ...localDraft }); },
      });
    } catch (e) {
      const aborted = e instanceof DOMException && e.name === "AbortError";
      if (!aborted) localDraft.error = e instanceof Error ? e.message : "bilinmeyen";
    }
    setMessages((m) => [...m, {
      role: "assistant",
      content: localDraft.content
        || (localDraft.error ? `Hata: ${localDraft.error}` : "Dokümanda bu bilgi bulunamadı."),
      sources: localDraft.sources,
    }]);
    setDraft(null);
    setBusy(false);
    abortRef.current = null;
    refreshSessions();
  }

  function regenerate() {
    const lastUser = [...messages].reverse().find((m) => m.role === "user");
    if (lastUser) ask(lastUser.content, true);
  }

  function exportChat() {
    if (!messages.length) return;
    const title = sessions.find((s) => s.id === activeSession)?.title || "Sohbet";
    const lines = [`# ${title}`, ""];
    for (const m of messages) {
      lines.push(m.role === "user" ? "## Soru" : "## NotaSor", "", m.content, "");
      if (m.sources?.length) {
        lines.push("**Kaynaklar:**", "");
        for (const s of m.sources) lines.push(`- ${s.filename}, sayfa ${s.page}`);
        lines.push("");
      }
    }
    const blob = new Blob([lines.join("\n")], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${title.replace(/[\\/:*?<>|"]/g, "").trim().slice(0, 40) || "sohbet"}.md`;
    a.click();
    URL.revokeObjectURL(url);
  }

  async function handleUpload(files: FileList | null) {
    if (!files || !files.length) return;
    setUploadStatus(["Yükleniyor ve indeksleniyor…"]);
    try {
      const results = await uploadPdfs(files);
      setUploadStatus(results.map((r) =>
        r.error ? `err:${r.filename}: ${r.error}`
          : r.skipped ? `ok:${r.filename} zaten yüklü`
          : `ok:${r.filename}: ${r.chunk_count} chunk`
      ));
      refreshDocuments();
    } catch {
      setUploadStatus(["err:Yükleme hatası"]);
    } finally {
      if (fileRef.current) fileRef.current.value = "";
    }
  }

  async function removeDocument(id: number) {
    await deleteDocument(id);
    setSelectedDocs((d) => d.filter((x) => x !== id));
    refreshDocuments();
  }

  const activeTitle = sessions.find((s) => s.id === activeSession)?.title || (activeSession ? "Sohbet" : "Yeni Sohbet");
  const isEmpty = messages.length === 0 && !draft;
  const q = searchQuery.trim().toLowerCase();
  const visibleSessions = q.length > 0 && q.length < 2
    ? sessions.filter((s) => s.title.toLowerCase().includes(q))
    : sessions;

  return (
    <div className="layout">
      {sidebarOpen && <div className="overlay" onClick={() => setSidebarOpen(false)} />}

      <aside className={`sidebar ${sidebarOpen ? "open" : ""}`}>
        <div className="brand">
          <span className="brand-mark"><Icon name="book" size={16} /></span>
          <span className="brand-name">NotaSor</span>
        </div>
        <div className="pill-row">
          <span className="pill"><StatusDot ok={!!health?.db} /> DB</span>
          <span className="pill"><StatusDot ok={!!health?.ollama} /> Ollama</span>
        </div>

        <button className="new-chat-btn" onClick={newChat}>
          <Icon name="plus" size={16} /> Yeni Sohbet
        </button>

        <div className="search-box">
          <Icon name="search" size={14} />
          <input
            value={searchQuery}
            placeholder="Sohbetlerde ara…"
            onChange={(e) => setSearchQuery(e.target.value)}
            aria-label="Sohbetlerde ara"
          />
        </div>

        <h3>Sohbetler</h3>
        <ul className="session-list">
          {visibleSessions.length === 0 && <li className="muted empty-hint">
            {q ? "Eşleşen sohbet yok" : "Henüz sohbet yok"}
          </li>}
          {visibleSessions.map((s) => (
            <li key={s.id} className={s.id === activeSession ? "active" : ""}>
              {renamingId === s.id ? (
                <input
                  className="rename-input"
                  value={renameValue}
                  autoFocus
                  maxLength={80}
                  onChange={(e) => setRenameValue(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") commitRename();
                    if (e.key === "Escape") setRenamingId(null);
                  }}
                  onBlur={commitRename}
                />
              ) : (
                <>
                  <Icon name="chat" size={14} className="session-icon" />
                  <button className="session-btn" onClick={() => openSession(s.id)} title={s.title}>
                    {s.title || "Sohbet"}
                  </button>
                  <button className="icon-btn" title="Yeniden adlandır" aria-label="Yeniden adlandır"
                          onClick={() => startRename(s.id, s.title)}>
                    <Icon name="pencil" size={13} />
                  </button>
                  <button className="icon-btn" title="Sil" aria-label={`${s.title} sohbetini sil`}
                          onClick={() => removeSession(s.id)}>
                    <Icon name="trash" size={14} />
                  </button>
                </>
              )}
            </li>
          ))}
        </ul>

        {searchResults.length > 0 && (
          <div className="search-results">
            <div className="search-results-title">Mesajlarda ({searchResults.length})</div>
            {searchResults.map((r, i) => (
              <button key={i} className="result-item" onClick={() => openSession(r.session_id)}>
                <span className="result-session">{r.session_title}</span>
                <span className="result-snippet">
                  {r.role === "user" ? "Soru: " : ""}{r.content.slice(0, 90)}{r.content.length > 90 ? "…" : ""}
                </span>
              </button>
            ))}
          </div>
        )}

        <h3>Belgeler</h3>
        <input ref={fileRef} type="file" accept="application/pdf" multiple hidden
               onChange={(e) => handleUpload(e.target.files)} />
        <button
          className={`dropzone ${dragOver ? "drag" : ""}`}
          onClick={() => fileRef.current?.click()}
          onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
          onDragLeave={() => setDragOver(false)}
          onDrop={(e) => { e.preventDefault(); setDragOver(false); handleUpload(e.dataTransfer.files); }}
        >
          <Icon name="upload" size={16} /> PDF yükle veya bırak
        </button>
        {uploadStatus.length > 0 && (
          <div className="upload-status">
            {uploadStatus.map((line, i) => (
              <div key={i} className={line.startsWith("err:") ? "status-err" : "status-ok"}>
                {line.replace(/^(err|ok):/, "")}
              </div>
            ))}
          </div>
        )}

        <ul className="doc-list">
          {documents.length === 0 && <li className="muted empty-hint">Henüz belge yok</li>}
          {documents.map((d) => (
            <li key={d.id}>
              <label className="doc-label">
                <input type="checkbox" checked={selectedDocs.includes(d.id)}
                       onChange={(e) => setSelectedDocs((prev) =>
                         e.target.checked ? [...prev, d.id] : prev.filter((x) => x !== d.id))} />
                <span className="doc-name" title={d.filename}>{d.filename}</span>
                <span className="chunk-badge">{d.chunk_count}c</span>
              </label>
              <button className="icon-btn" title="Sil" aria-label={`${d.filename} belgesini sil`} onClick={() => removeDocument(d.id)}>
                <Icon name="trash" size={14} />
              </button>
            </li>
          ))}
        </ul>
        {selectedDocs.length > 0 && (
          <div className="filter-note">{selectedDocs.length} belge filtreleniyor</div>
        )}

        <h3>Ayarlar</h3>
        <label className="setting">
          <span className="setting-row">Top K <span className="value">{topK}</span></span>
          <input type="range" min={1} max={15} value={topK}
                 onChange={(e) => setTopK(Number(e.target.value))} />
        </label>
        <label className="setting">
          <span className="setting-row">Model</span>
          <select value={model} onChange={(e) => setModel(e.target.value)}>
            <option value="qwen2.5:7b">qwen2.5:7b</option>
            <option value="llama3.1:8b">llama3.1:8b</option>
          </select>
        </label>
      </aside>

      <main className="chat">
        <header className="chat-topbar">
          <button className="menu-btn" aria-label="Menü" onClick={() => setSidebarOpen(true)}>
            <Icon name="menu" size={20} />
          </button>
          <span className="chat-title">{activeTitle}</span>
          {messages.length > 0 && (
            <button className="export-btn" onClick={exportChat} title="Sohbeti Markdown olarak indir">
              <Icon name="download" size={15} /> Dışa aktar
            </button>
          )}
        </header>

        <div className="messages">
          {isEmpty && (
            <div className="empty">
              <div className="empty-logo"><Icon name="book" size={26} /></div>
              <h1>NotaSor</h1>
              <p>PDF yükleyin, sorun — cevabın kaynaklarını görün.</p>
              <div className="chips">
                {SUGGESTIONS.map((s) => (
                  <button key={s} className="chip" onClick={() => ask(s)} disabled={busy}>{s}</button>
                ))}
              </div>
            </div>
          )}
          {messages.map((m, i) => (
            <div key={i} className={`msg ${m.role}`}>
              {m.role === "assistant" && <span className="avatar"><Icon name="book" size={14} /></span>}
              <div className="bubble">
                {m.role === "assistant" ? <Markdown>{m.content}</Markdown> : m.content}
                {m.role === "assistant" && m.sources && m.sources.length > 0 && <SourcesList sources={m.sources} />}
              </div>
              {m.role === "assistant" && (
                <MsgActions
                  content={m.content}
                  createdAt={m.created_at}
                  canRegenerate={i === messages.length - 1}
                  onRegenerate={regenerate}
                />
              )}
            </div>
          ))}
          {draft && (
            <div className="msg assistant">
              <span className="avatar"><Icon name="book" size={14} /></span>
              <div className="bubble">
                {draft.content
                  ? <Markdown>{draft.content}</Markdown>
                  : (
                    <span className="typing" aria-label="Yanıt hazırlanıyor">
                      <span /><span /><span />
                    </span>
                  )}
                {draft.error && <div className="error">{draft.error}</div>}
                {draft.sources.length > 0 && <SourcesList sources={draft.sources} />}
              </div>
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        <form className="composer" onSubmit={(e) => { e.preventDefault(); if (busy) { stop(); return; } ask(input); }}>
          <div className="composer-inner">
            <textarea
              ref={taRef}
              rows={1}
              value={input}
              placeholder="Sorunuzu yazın…"
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey && !busy) { e.preventDefault(); ask(input); }
              }}
              disabled={busy}
            />
            {busy ? (
              <button type="button" className="send-btn stop" aria-label="Durdur" title="Durdur" onClick={stop}>
                <Icon name="stop" size={16} />
              </button>
            ) : (
              <button type="submit" className="send-btn" aria-label="Gönder" disabled={!input.trim()}>
                <Icon name="send" size={17} />
              </button>
            )}
          </div>
          <div className="composer-hint">Enter ile gönder · Shift+Enter yeni satır</div>
        </form>
      </main>
    </div>
  );
}
