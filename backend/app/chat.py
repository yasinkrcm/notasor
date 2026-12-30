"""Sohbet geçmişi kalıcılığı: PostgreSQL'de oturum ve mesaj saklama."""

from __future__ import annotations

import json
from typing import Any

import psycopg

from app.config import Settings, get_settings
from app.db import get_connection

CHAT_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS chat_sessions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  title TEXT NOT NULL,
  created_at TIMESTAMPTZ DEFAULT now()
);
CREATE TABLE IF NOT EXISTS chat_messages (
  id SERIAL PRIMARY KEY,
  session_id UUID REFERENCES chat_sessions(id) ON DELETE CASCADE,
  role TEXT NOT NULL,
  content TEXT NOT NULL,
  sources JSONB,
  created_at TIMESTAMPTZ DEFAULT now()
);
CREATE INDEX IF NOT EXISTS chat_messages_session_idx ON chat_messages (session_id);
"""


def init_chat_schema(settings: Settings | None = None) -> None:
    """Sohbet tablolarını idempotent oluşturur."""
    s = settings or get_settings()
    with get_connection(s) as conn, conn.cursor() as cur:
        cur.execute(CHAT_SCHEMA_SQL)
    conn.commit()


def create_session(title: str, settings: Settings | None = None) -> dict:
    """Yeni sohbet oturumu açar."""
    s = settings or get_settings()
    with get_connection(s) as conn, conn.cursor() as cur:
        cur.execute(
            "INSERT INTO chat_sessions (title) VALUES (%s) RETURNING id, title, created_at",
            (title[:80] or "Yeni sohbet",),
        )
        row = cur.fetchone()
    conn.commit()
    return {"id": str(row[0]), "title": row[1], "created_at": row[2].isoformat()}


def list_sessions(settings: Settings | None = None) -> list[dict]:
    """Oturumları en son mesaj tarihine göre listeler."""
    s = settings or get_settings()
    with get_connection(s) as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT s.id, s.title, s.created_at, COUNT(m.id)
            FROM chat_sessions s LEFT JOIN chat_messages m ON m.session_id = s.id
            GROUP BY s.id ORDER BY COALESCE(MAX(m.created_at), s.created_at) DESC
            """
        )
        return [
            {"id": str(r[0]), "title": r[1], "created_at": r[2].isoformat(), "message_count": r[3]}
            for r in cur.fetchall()
        ]


def get_messages(session_id: str, settings: Settings | None = None) -> list[dict]:
    """Bir oturumun mesajlarını sırayla döndürür."""
    s = settings or get_settings()
    with get_connection(s) as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT role, content, sources, created_at
            FROM chat_messages WHERE session_id = %s ORDER BY id
            """,
            (session_id,),
        )
        return [
            {
                "role": r[0], "content": r[1],
                "sources": r[2] if r[2] is not None else [],
                "created_at": r[3].isoformat(),
            }
            for r in cur.fetchall()
        ]


def add_message(
    session_id: str,
    role: str,
    content: str,
    sources: list[dict[str, Any]] | None = None,
    settings: Settings | None = None,
) -> None:
    """Mesajı (ve varsa kaynak listesini JSONB olarak) kaydeder."""
    s = settings or get_settings()
    with get_connection(s) as conn, conn.cursor() as cur:
        cur.execute(
            "INSERT INTO chat_messages (session_id, role, content, sources) VALUES (%s, %s, %s, %s)",
            (session_id, role, content, json.dumps(sources or [], ensure_ascii=False)),
        )
        if role == "user":
            # İlk kullanıcı mesajı oturum başlığı olur (varsa).
            cur.execute(
                """
                UPDATE chat_sessions SET title = %s
                WHERE id = %s
                  AND title IN ('Yeni sohbet', 'New chat')
                """,
                (content[:80], session_id),
            )
    conn.commit()


def rename_session(session_id: str, title: str, settings: Settings | None = None) -> dict:
    """Oturum başlığını günceller."""
    s = settings or get_settings()
    with get_connection(s) as conn, conn.cursor() as cur:
        cur.execute(
            "UPDATE chat_sessions SET title = %s WHERE id = %s RETURNING title",
            (title.strip()[:80] or "Sohbet", session_id),
        )
        row = cur.fetchone()
    conn.commit()
    return {"id": session_id, "title": row[0]}


def delete_session(session_id: str, settings: Settings | None = None) -> None:
    """Oturumu ve mesajlarını (CASCADE) siler."""
    s = settings or get_settings()
    with get_connection(s) as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM chat_sessions WHERE id = %s", (session_id,))
    conn.commit()
