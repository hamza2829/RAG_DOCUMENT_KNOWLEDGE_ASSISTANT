from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import psycopg
from pgvector.psycopg import Vector
from pgvector.psycopg import register_vector
from sentence_transformers import SentenceTransformer

ROOT = Path(__file__).resolve().parents[1]
QUESTIONS_PATH = ROOT / "evaluation" / "questions.json"


@dataclass(frozen=True)
class Settings:
    host: str
    port: int
    db: str
    user: str
    password: str
    embedding_model: str

    def dsn(self) -> str:
        return f"postgresql://{self.user}:{self.password}@{self.host}:{self.port}/{self.db}"


def load_settings() -> Settings:
    return Settings(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        db=os.getenv("POSTGRES_DB", "ragdb"),
        user=os.getenv("POSTGRES_USER", "rag"),
        password=os.getenv("POSTGRES_PASSWORD", "ragpassword"),
        embedding_model=os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2"),
    )


def retrieve_top_k(
    conn: psycopg.Connection,
    query_embedding: list[float],
    *,
    top_k: int,
    group_name: Optional[str] = None,
    doc_type: Optional[str] = None,
) -> list[dict]:
    query_vec = Vector(query_embedding)
    filters = []
    params: list[object] = [query_vec]

    if group_name:
        filters.append("d.group_name = %s")
        params.append(group_name)
    if doc_type:
        filters.append("d.doc_type = %s")
        params.append(doc_type)

    where_clause = ""
    if filters:
        where_clause = "WHERE " + " AND ".join(filters)

    sql = f"""
        SELECT
            d.file_name,
            d.group_name,
            d.doc_type,
            c.chunk_index,
            (1 - (c.embedding <=> %s::vector)) AS similarity
        FROM chunks c
        JOIN documents d ON d.id = c.document_id
        {where_clause}
        ORDER BY c.embedding <=> %s::vector
        LIMIT {int(top_k)}
    """

    params2 = params + [query_vec]
    with conn.cursor() as cur:
        cur.execute(sql, params2)
        rows = cur.fetchall()

    return [
        {
            "file_name": r[0],
            "group_name": r[1],
            "doc_type": r[2],
            "chunk_index": int(r[3]),
            "similarity": float(r[4] or 0.0),
        }
        for r in rows
    ]


def main() -> None:
    if not QUESTIONS_PATH.exists():
        raise SystemExit(f"Missing {QUESTIONS_PATH}")

    settings = load_settings()
    model = SentenceTransformer(settings.embedding_model)

    questions = json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))

    with psycopg.connect(settings.dsn(), autocommit=True) as conn:
        register_vector(conn)

        top1_correct = 0
        top5_correct = 0

        for i, item in enumerate(questions, start=1):
            q = item["question"]
            expected_doc = item.get("expected_doc")

            q_vec = model.encode([q], normalize_embeddings=True)[0].tolist()
            hits = retrieve_top_k(conn, q_vec, top_k=5)

            predicted_top1 = hits[0]["doc_type"] if hits else None
            predicted_top5 = {h["doc_type"] for h in hits}

            if expected_doc is not None and predicted_top1 == expected_doc:
                top1_correct += 1
            if expected_doc is not None and expected_doc in predicted_top5:
                top5_correct += 1

            print(
                f"[{i:02d}] Q: {q}\n"
                f"     expected={expected_doc} top1={predicted_top1} top5={sorted(predicted_top5)}\n"
            )

    n = len(questions)
    print("=" * 60)
    print(f"Top-1 accuracy: {top1_correct}/{n} = {top1_correct / n:.2%}")
    print(f"Top-5 accuracy: {top5_correct}/{n} = {top5_correct / n:.2%}")


if __name__ == "__main__":
    main()
