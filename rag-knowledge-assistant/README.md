# RAG Enterprise Document Assistant

Local, free, end-to-end Retrieval-Augmented Generation (RAG) system:
- **Backend**: FastAPI + Uvicorn
- **Vector DB**: PostgreSQL + **pgvector**
- **Embeddings**: SentenceTransformers (`all-MiniLM-L6-v2`, dim=384)
- **LLM**: Ollama (local), default `llama3.1:8b`
- **UI**: Streamlit

## Architecture (high level)
1. Upload PDF/DOCX with metadata (`group_name`, `doc_type`).
2. Backend extracts text, chunks it (~800 words, 150 overlap).
3. Backend embeds chunks with SentenceTransformers.
4. Stores documents + chunks + embeddings in Postgres (pgvector).
5. Chat: embed question → vector search (Top-K) → strict prompt → Ollama generate.
6. Response includes **sources** (file + chunk index + metadata + similarity score).

## One-command run
### 1) Create `.env`
Copy and edit:
- `.env.example` → `.env`

### 2) Start everything
From repo root:
```bash
docker compose up --build
```

Services:
- UI: http://localhost:8501
- API: http://localhost:8000/docs
- Ollama: http://localhost:11434
- Postgres: localhost:5432

## Important: pull an Ollama model (first time)
The Ollama container starts empty. Pull a model once:
```bash
docker compose exec ollama ollama pull llama3.1:8b
# or
docker compose exec ollama ollama pull mistral:7b
```
2) Run the helper script:
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run_local.ps1
```

If you see an error like `must be owner of table documents`, fix table ownership (tables may have been created under the `postgres` role) and re-run:
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\fix_db_ownership.ps1
.\backend\.venv\Scripts\python.exe .\backend\db\init_db.py
powershell -ExecutionPolicy Bypass -File .\scripts\run_local.ps1
```

### Installing pgvector on Windows (PostgreSQL 17)
If `CREATE EXTENSION vector;` fails with “extension is not available”, pgvector is not installed in your Postgres server.

The official pgvector Windows install method is to **build it with Visual Studio Build Tools** (C++), then `nmake install` into your Postgres folder.

This repo includes a helper script:
```powershell
# Run PowerShell as Administrator
powershell -ExecutionPolicy Bypass -File .\scripts\install_pgvector_windows.ps1 -PgRoot "C:\Program Files\PostgreSQL\17"
```

After install, you should have:
- `C:\Program Files\PostgreSQL\17\share\extension\vector.control`
- `C:\Program Files\PostgreSQL\17\lib\vector.dll`

Then run (in your `ragdb` database):
```sql
CREATE EXTENSION vector;
```

Note: DBeaver (even Enterprise) is just a DB client; it can run SQL, but it can’t install server-side extensions by itself.

### Run
1) Copy local env template:
  - `.env.local.example` → `.env`
2) Run the helper script:
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run_local.ps1

If you see an error like `must be owner of table documents`, fix table ownership (tables may have been created under the `postgres` role) and re-run:

powershell -ExecutionPolicy Bypass -File .\scripts\fix_db_ownership.ps1

Then:

.backend\.venv\Scripts\python.exe .\backend\db\init_db.py
powershell -ExecutionPolicy Bypass -File .\scripts\run_local.ps1
```

This will:
- Create Python venvs for backend and UI
- Install dependencies
- Apply the DB schema from `backend/db/schema.sql`
- Start FastAPI on `http://localhost:8000`
- Start Streamlit on `http://localhost:8501`

## How to upload + query
1. Open the Streamlit UI (8501).
2. Upload a PDF/DOCX and set:
   - `group_name` (e.g. `Laser Tech Team`)
   - `doc_type` (e.g. `policy`, `report`, `paper`)
3. Use the Chat box to ask questions.
4. See answer + retrieved sources.

## API endpoints
- `POST /upload` (multipart form)
  - fields: `file`, `group_name`, `doc_type`
  - returns: `{ document_id, chunks_created }`
- `POST /chat`
  - body: `{ question, top_k?, filters? }`
  - returns: `{ answer, sources: [...] }`
- `GET /documents`

## Evaluation (retrieval-only)
This runs **retrieval only** and prints Top-1 and Top-5 accuracy.

### Option A: run locally (recommended)
Create a local venv and install deps:
```bash
pip install -r backend/requirements.txt
```
Run:
```bash
python evaluation/run_eval.py
```

### Option B: run with docker (advanced)
You can run it from your host python using the Postgres port mapping.

## Screenshots (placeholders)
- Upload UI: (add screenshot)
- Chat UI with citations: (add screenshot)

## Notes / Troubleshooting
- If `Ollama is not reachable yet`, wait ~10–30s and retry.
- If retrieval is slow, consider increasing RAM or using a smaller model.
- pgvector IVFFLAT index quality improves after the DB has data and `ANALYZE` runs.
