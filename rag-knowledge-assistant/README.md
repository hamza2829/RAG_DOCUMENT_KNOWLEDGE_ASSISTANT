# RAG Enterprise Document Assistant

End-to-end Retrieval-Augmented Generation (RAG) system:
- **Backend**: FastAPI + Uvicorn
- **Vector DB**: PostgreSQL + **pgvector**
- **Embeddings**: SentenceTransformers (`all-MiniLM-L6-v2`, dim=384)
- **LLM**: either **Ollama (local)** or a hosted **OpenAI-compatible API** (Groq, xAI, etc.)
- **UI**: Streamlit

## Architecture (high level)
1. Upload PDF/DOCX with metadata (`group_name`, `doc_type`).
2. Backend extracts text, chunks it, embeds chunks.
3. Stores documents + chunks + embeddings in Postgres (pgvector).
4. Chat: embed question → vector search (Top-K) → strict prompt → LLM generate.
5. Response includes **sources** (file + chunk index + metadata + similarity score).

The prompt instructs the LLM:
- Answer **only** using retrieved context.
- If missing, respond exactly: `Not found in documents.`

## Quickstart (Windows, no Docker)

### Prerequisites
- Python 3.11 (recommended)
- PostgreSQL 17
- pgvector installed for your Postgres server (see below)
- One of:
  - Ollama Desktop (local, free)
  - A hosted OpenAI-compatible API key (Groq/xAI/etc.)

### 1) Create `.env`
From repo root, copy:
- `.env.local.example` → `.env`

Important:
- Keep your API keys in `.env` locally.
- Do not paste keys into issues/chat.

### 2) Run
From repo root:
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run_local.ps1
```

It will:
- Create venvs (`backend/.venv`, `ui/.venv`)
- Install dependencies
- Apply DB schema (`backend/db/schema.sql` via `backend/db/init_db.py`)
- Start:
  - Backend: http://127.0.0.1:8000/docs
  - UI: http://127.0.0.1:8501

If `LLM_PROVIDER=openai_compatible`, the script also prints the active `OPENAI_BASE_URL` and `OPENAI_MODEL` so you can confirm which provider you’re calling.

## LLM configuration

### Option A: Ollama (local)
In `.env`:
```dotenv
LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.1:8b
```

Then (first time):
```powershell
ollama pull llama3.1:8b
```

### Option B: Groq / OpenAI-compatible hosted API
In `.env`:
```dotenv
LLM_PROVIDER=openai_compatible
OPENAI_BASE_URL=https://api.groq.com/openai/v1
OPENAI_API_KEY=YOUR_KEY
OPENAI_MODEL=llama-3.1-8b-instant
```

If you’re unsure about the model name, check the provider’s models list (Groq):
- https://api.groq.com/openai/v1/models

### Option C: xAI (OpenAI-compatible)
In `.env`:
```dotenv
LLM_PROVIDER=openai_compatible
OPENAI_BASE_URL=https://api.x.ai/v1
OPENAI_API_KEY=YOUR_KEY
OPENAI_MODEL=grok-3-mini
```

## How to verify it’s answering properly

### 1) Sanity checks
- Backend: http://127.0.0.1:8000/health
- Documents: http://127.0.0.1:8000/documents

### 2) Grounding check (recommended)
Ask a question whose answer is definitely present in one document.
Then confirm:
- The UI shows sources (right file + chunk index)
- The answer matches those sources

### 3) Hallucination check
Ask something you know is not in your docs.
Correct behavior: `Not found in documents.`

## API endpoints
- `POST /upload` (multipart form)
  - fields: `file`, `group_name`, `doc_type`
  - returns: `{ document_id, chunks_created }`
- `POST /chat`
  - body: `{ question, top_k?, filters? }`
  - returns: `{ answer, sources: [...] }`
- `GET /documents`
- `GET /health`

## Evaluation (retrieval-only)
Runs retrieval only and prints Top-1 and Top-5 accuracy.

```powershell
cd .\evaluation
..\backend\.venv\Scripts\python.exe .\run_eval.py
```

If your accuracy is low, common causes are:
- Your `evaluation/questions.json` doesn’t match your uploaded documents
- The `doc_type` labels you used during upload differ from `expected_doc`

## Installing pgvector on Windows (PostgreSQL 17)
If `CREATE EXTENSION vector;` fails with “extension is not available”, pgvector isn’t installed in your Postgres server.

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

## Troubleshooting
- `must be owner of table documents`:
  ```powershell
  powershell -ExecutionPolicy Bypass -File .\scripts\fix_db_ownership.ps1
  powershell -ExecutionPolicy Bypass -File .\scripts\run_local.ps1
  ```
- Slow first response: the first call can be slow while the model warms up.
- If you see provider/key errors, confirm `.env` has the correct `OPENAI_BASE_URL` for the key you’re using.

## Docker (optional)
If you want a Docker-based run:
1) Copy `.env.example` → `.env`
2) Run:
```bash
docker compose up --build
```

