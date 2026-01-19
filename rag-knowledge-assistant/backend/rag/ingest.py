from __future__ import annotations

import io
import logging
import uuid
from dataclasses import dataclass
from typing import Literal, Tuple

from docx import Document as DocxDocument
from pgvector.psycopg import Vector
from pypdf import PdfReader

from db.database import Database
from rag.chunking import chunk_text
from rag.embeddings import embed_texts

logger = logging.getLogger(__name__)


SupportedDocType = Literal["pdf", "docx"]


@dataclass(frozen=True)
class IngestResult:
    document_id: str
    chunks_created: int


def detect_type(file_name: str) -> SupportedDocType:
    lower = file_name.lower()
    if lower.endswith(".pdf"):
        return "pdf"
    if lower.endswith(".docx"):
        return "docx"
    raise ValueError("Unsupported file type. Upload .pdf or .docx")


def extract_text_pdf(file_bytes: bytes) -> str:
    reader = PdfReader(io.BytesIO(file_bytes))
    parts: list[str] = []
    for page in reader.pages:
        try:
            txt = page.extract_text() or ""
        except Exception:
            txt = ""
        if txt.strip():
            parts.append(txt)
    return "\n\n".join(parts)


def extract_text_docx(file_bytes: bytes) -> str:
    doc = DocxDocument(io.BytesIO(file_bytes))
    parts: list[str] = []
    for p in doc.paragraphs:
        t = (p.text or "").strip()
        if t:
            parts.append(t)
    return "\n".join(parts)


def extract_text(file_name: str, file_bytes: bytes) -> str:
    doc_type = detect_type(file_name)
    if doc_type == "pdf":
        return extract_text_pdf(file_bytes)
    return extract_text_docx(file_bytes)


def ingest_document(
    db: Database,
    *,
    file_name: str,
    file_bytes: bytes,
    group_name: str,
    doc_type: str,
) -> IngestResult:
    logger.info("Ingest started: file=%s group=%s type=%s", file_name, group_name, doc_type)

    extracted = extract_text(file_name, file_bytes)
    chunks = chunk_text(extracted, chunk_size_words=800, overlap_words=150, min_chunk_words=80)
    if not chunks:
        raise ValueError("No usable text found after extraction/chunking.")

    embeddings = embed_texts([c.text for c in chunks])
    if len(embeddings) != len(chunks):
        raise RuntimeError("Embedding generation failed")

    document_id = str(uuid.uuid4())

    with db.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO documents (id, file_name, group_name, doc_type)
                VALUES (%s, %s, %s, %s)
                """,
                (document_id, file_name, group_name, doc_type),
            )

            for c, emb in zip(chunks, embeddings):
                chunk_id = str(uuid.uuid4())
                cur.execute(
                    """
                    INSERT INTO chunks (id, document_id, chunk_index, chunk_text, embedding)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (chunk_id, document_id, c.chunk_index, c.text, Vector(emb)),
                )

    logger.info("Ingest done: document_id=%s chunks=%d", document_id, len(chunks))
    return IngestResult(document_id=document_id, chunks_created=len(chunks))
