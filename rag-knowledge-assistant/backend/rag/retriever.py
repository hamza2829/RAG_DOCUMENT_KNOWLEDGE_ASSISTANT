from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional

from pgvector.psycopg import Vector

from db.database import Database

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class RetrievedChunk:
    file_name: str
    group_name: str
    doc_type: str
    chunk_index: int
    chunk_text: str
    similarity_score: float


def retrieve_top_k(
    db: Database,
    *,
    query_embedding: list[float],
    top_k: int,
    group_name: Optional[str] = None,
    doc_type: Optional[str] = None,
) -> list[RetrievedChunk]:
    top_k = max(1, min(int(top_k), 20))

    query_vec = Vector(query_embedding)

    filters: list[str] = []
    params: list[object] = []

    # Vector parameter always first because we use it multiple times
    params.append(query_vec)

    if group_name:
        filters.append("d.group_name = %s")
        params.append(group_name)
    if doc_type:
        filters.append("d.doc_type = %s")
        params.append(doc_type)

    where_clause = ""
    if filters:
        where_clause = "WHERE " + " AND ".join(filters)

    # pgvector cosine distance operator: <=>
    # similarity = 1 - distance (bounded approx 0..1 for normalized embeddings)
    sql = f"""
        SELECT
            d.file_name,
            d.group_name,
            d.doc_type,
            c.chunk_index,
            c.chunk_text,
            (1 - (c.embedding <=> %s::vector)) AS similarity
        FROM chunks c
        JOIN documents d ON d.id = c.document_id
        {where_clause}
        ORDER BY c.embedding <=> %s::vector
        LIMIT {top_k}
    """

    # vector used twice
    params_for_query = params + [query_vec]

    with db.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params_for_query)
            rows = cur.fetchall()

    results: list[RetrievedChunk] = []
    for r in rows:
        results.append(
            RetrievedChunk(
                file_name=r[0],
                group_name=r[1],
                doc_type=r[2],
                chunk_index=int(r[3]),
                chunk_text=r[4],
                similarity_score=float(r[5] or 0.0),
            )
        )

    logger.info("Retrieved %d chunks (top_k=%d)", len(results), top_k)
    return results
