#!/usr/bin/env bash
# NotaSor tek komutla başlatma: Ollama + Docker stack (db, frontend) + backend.
# Kullanım: ./start.sh
set -euo pipefail
cd "$(dirname "$0")"

# 1) Ollama host'ta (brew servisi; KeepAlive sayesinde çökerse kendisi döner)
if ! curl -sf http://localhost:11434/api/tags >/dev/null; then
  brew services start ollama || true
  # servis hazır olana kadar bekle
  until curl -sf http://localhost:11434/api/tags >/dev/null; do sleep 1; done
fi

# 2) Docker stack: db + frontend (backend stub dahil, hibrit mod)
docker compose up -d

# 3) Backend host'taki .venv ile; port 8000 boşsa başlat
if ! lsof -nP -iTCP:8000 -sTCP:LISTEN >/dev/null 2>&1; then
  echo "backend başlatılıyor (8000)…"
  (cd backend && nohup ../.venv/bin/uvicorn app.main:app --port 8000 \
    > /tmp/notasor-backend.log 2>&1 &)
fi

# 4) Sağlık kontrolü
echo -n "durum: "; curl -sf http://localhost:8000/api/health || echo "(backend hazır oluyor)"
echo "→ NotaSor: http://localhost:3100"
