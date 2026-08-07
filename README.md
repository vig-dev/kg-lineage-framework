# Knowledge Graph-Based Framework for Lineage, Impact Analysis and Root Cause Identification

BITS Pilani WILP MTech Dissertation project. See `docs/System_Design_Document.md` for
the full design reference and `docs/Project_Checklist.md` for the sequenced task list.

Current status: **Phase 1 — repository scaffold complete.** All endpoints and engines
are stubs (`NotImplementedError`) until their respective phases in the checklist.

## Structure

```
backend/    FastAPI service — metadata ingestion, graph construction, analysis engines
frontend/   React + React Flow visualization
data/       Synthetic evaluation datasets and seed data
docs/       Design doc and checklist (source of truth for all decisions)
```

## Backend setup

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --app-dir .
```

Visit `http://localhost:8000/docs` for the interactive OpenAPI/Swagger UI.
Visit `http://localhost:8000/health` to confirm it's running.

Run tests:
```bash
pytest tests -v
```

## Frontend setup

```bash
cd frontend
npm install
npm run dev
```

Visit `http://localhost:5173`.

## Docker (both services)

```bash
docker compose up --build
```

## Database

SQLite database is created automatically at `backend/data/metadata.db` on backend
startup (`init_db()` in `app/db/connection.py`), applying `app/db/schema.sql`. Safe
to delete and restart to reset. (This is the live runtime DB — separate from the
top-level `data/synthetic/` and `data/seed/` folders, which hold versioned evaluation
fixtures, not the app's working database.)
