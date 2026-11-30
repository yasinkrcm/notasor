"use client";

/* NotaSor API istemcisi: backend FastAPI'ye bağlanır.
   next.config.mjs /api rewrite'ı sayesinde aynı origin'den çağrılır. */

export interface SourceRef {
  filename: string;
  page: number;
  score: number;
  content: string;
}

export interface Message {
  role: "user" | "assistant";
  content: string;
  sources?: SourceRef[];
}

export interface Session {
  id: string;
  title: string;
  created_at: string;
  message_count: number;
}

export interface DocumentInfo {
  id: number;
  filename: string;
  page_count: number;
  chunk_count: number;
}

export interface ChatOptions {
  sessionId: string | null;
  question: string;
  topK: number;
  model: string;
  documentIds: number[];
  onSession: (id: string, rewritten: string) => void;
  onSources: (sources: SourceRef[]) => void;
  onToken: (text: string) => void;
  onError: (message: string) => void;
}

export async function sendChat(opts: ChatOptions): Promise<void> {
  const resp = await fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      session_id: opts.sessionId,
      question: opts.question,
      top_k: opts.topK,
      model: opts.model || undefined,
      document_ids: opts.documentIds.length ? opts.documentIds : undefined,
    }),
  });
  if (!resp.ok || !resp.body) {
    throw new Error(`Sunucu hatası (${resp.status})`);
  }

  const reader = resp.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const events = buffer.split("\n\n");
    buffer = events.pop() ?? "";
    for (const raw of events) {
      const eventLine = raw.split("\n").find((l) => l.startsWith("event: "));
      const dataLine = raw.split("\n").find((l) => l.startsWith("data: "));
      if (!eventLine || !dataLine) continue;
      const event = eventLine.slice(7);
      const data = JSON.parse(dataLine.slice(6));
      if (event === "session") opts.onSession(data.session_id, data.rewritten_question);
      else if (event === "sources") opts.onSources(data.sources);
      else if (event === "token") opts.onToken(data.text);
      else if (event === "error") opts.onError(data.message);
    }
  }
}

export async function fetchSessions(): Promise<Session[]> {
  const r = await fetch("/api/sessions");
  const d = await r.json();
  return d.sessions;
}

export async function fetchMessages(sessionId: string): Promise<Message[]> {
  const r = await fetch(`/api/sessions/${sessionId}`);
  const d = await r.json();
  return d.messages;
}

export async function deleteSession(sessionId: string): Promise<void> {
  await fetch(`/api/sessions/${sessionId}`, { method: "DELETE" });
}

export async function fetchDocuments(): Promise<DocumentInfo[]> {
  const r = await fetch("/api/documents");
  const d = await r.json();
  return d.documents;
}

export async function deleteDocument(id: number): Promise<void> {
  await fetch(`/api/documents/${id}`, { method: "DELETE" });
}

export async function uploadPdfs(files: FileList): Promise<{ filename: string; skipped?: boolean; error?: string; chunk_count?: number }[]> {
  const form = new FormData();
  for (const f of Array.from(files)) form.append("files", f);
  const r = await fetch("/api/upload", { method: "POST", body: form });
  const d = await r.json();
  return d.results;
}
