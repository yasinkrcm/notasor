# PROGRESS — İlerleme Notları

## Aşama 0 — Plan, iskelet, DB ✅
- `git init` yapıldı; PLAN.md, DECISIONS.md, .gitignore, requirements.txt, docker-compose.yml, .env.example, config.py, db.py yazıldı.
- Ortam kurulumu: Docker zaten vardı; `brew install python@3.12 ollama` ile Python 3.12 venv (.venv) ve Ollama kuruldu. Sistem Python 3.15'ti; torch uyumu için 3.12 seçildi (D2).
- Ollama ilk pull denemesi DNS hatasıyla başarısız oldu, ağ düzeldikten sonra tekrar başlatıldı (modeller arka planda iniyor).
- `docker compose up -d` → notasor-db ayağa kalktı (healthy).
- `init_schema()` iki kez koşuldu, idempotent — hatasız.
- Not: `psycopg[pool]` extra'sı ilk koşuda eksik fark edildi, requirements'a eklendi.
- Kabul kriterleri: ✅ DB kalktı, ✅ init_schema idempotent.
