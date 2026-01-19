from __future__ import annotations

import logging
from typing import Any, Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from config import settings
from db.database import get_db
from rag.embeddings import embed_text
from rag.generator import build_prompt, generate
from rag.ingest import ingest_document
from rag.retriever import retrieve_top_k

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s - %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI(title="RAG Enterprise Document Assistant", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"]
    ,
    allow_credentials=True,
    allow_methods=["*"]
    ,
    allow_headers=["*"]
    ,
)


class ChatFilters(BaseModel):
    group_name: Optional[str] = None
    doc_type: Optional[str] = None


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=3)
    top_k: int = Field(default=settings.top_k_default, ge=1, le=20)
    filters: Optional[ChatFilters] = None


class SourceItem(BaseModel):
    file_name: str
    chunk_index: int
    group_name: str
    doc_type: str
    similarity_score: float


class ChatResponse(BaseModel):
    answer: str
    sources: list[SourceItem]


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/documents")
def list_documents() -> list[dict[str, Any]]:
    db = get_db()
    with db.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, file_name, group_name, doc_type, uploaded_at
                FROM documents
                ORDER BY uploaded_at DESC
                """
            )
            rows = cur.fetchall()

    return [
        {
            "id": str(r[0]),
            "file_name": r[1],
            "group_name": r[2],
            "doc_type": r[3],
            "uploaded_at": r[4].isoformat() if r[4] else None,
        }
        for r in rows
    ]


@app.post("/upload")
def upload(
    file: UploadFile = File(...),
    group_name: str = Form(...),
    doc_type: str = Form(...),
) -> dict[str, Any]:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename")

    if not group_name.strip() or not doc_type.strip():
        raise HTTPException(status_code=400, detail="group_name and doc_type are required")

    try:
        file_bytes = file.file.read()
        if not file_bytes:
            raise HTTPException(status_code=400, detail="Empty file")

        db = get_db()
        result = ingest_document(
            db,
            file_name=file.filename,
            file_bytes=file_bytes,
            group_name=group_name.strip(),
            doc_type=doc_type.strip(),
        )
        return {"document_id": result.document_id, "chunks_created": result.chunks_created}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        logger.exception("Upload failed")
        raise HTTPException(status_code=500, detail=f"Upload failed: {e}") from e


@app.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest) -> ChatResponse:
    db = get_db()
    try:
        q_embed = embed_text(req.question)

        group_name = req.filters.group_name if req.filters else None
        doc_type = req.filters.doc_type if req.filters else None

        retrieved = retrieve_top_k(
            db,
            query_embedding=q_embed,
            top_k=req.top_k,
            group_name=group_name,
            doc_type=doc_type,
        )

        if not retrieved:
            return ChatResponse(answer="Not found in documents.", sources=[])

        context_blocks: list[str] = []
        for r in retrieved:
            # include strict citation tag inside the context
            context_blocks.append(
                f"[SOURCE file={r.file_name} chunk={r.chunk_index} group={r.group_name} type={r.doc_type}]\n"
                f"{r.chunk_text}"
            )

        prompt = build_prompt(question=req.question, context_blocks=context_blocks)
        llm = generate(prompt)

        sources = [
            SourceItem(
                file_name=r.file_name,
                chunk_index=r.chunk_index,
                group_name=r.group_name,
                doc_type=r.doc_type,
                similarity_score=r.similarity_score,
            )
            for r in retrieved
        ]
        return ChatResponse(answer=llm.text, sources=sources)

    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e)) from e
    except Exception as e:
        logger.exception("Chat failed")
        raise HTTPException(status_code=500, detail=f"Chat failed: {e}") from e
