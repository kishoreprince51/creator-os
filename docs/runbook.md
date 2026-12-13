# Run instructions

## Backend
1. cd backend
2. python -m venv .venv (or use provided venv)
3. pip install -r requirements.txt
4. cp .env.example .env (adjust as needed)
5. uvicorn app.main:app --host 127.0.0.1 --port 8000

## Frontend
1. cd frontend
2. npm install
3. npm run dev

## Database
- Default uses SQLite file `creatoros.db`.
- For Postgres, set DATABASE_URL and run docker compose up -d postgres.
- Alembic migrations: `alembic upgrade head`.

## Tests
- Backend: `cd backend && pytest -q`
- Frontend build: `cd frontend && npm run build`
