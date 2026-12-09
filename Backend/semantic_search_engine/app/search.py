"""Metadata-aware vector search with a legacy-schema compatibility fallback."""

import os

from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError

try:
    from .database import SessionLocal
    from .embedder import generate_embedding
except ImportError:  # pragma: no cover - direct script compatibility
    from database import SessionLocal
    from embedder import generate_embedding


MAX_COSINE_DISTANCE = float(os.getenv("RETRIEVAL_MAX_COSINE_DISTANCE", "1.0"))
if not 0.0 <= MAX_COSINE_DISTANCE <= 2.0:
    raise ValueError("RETRIEVAL_MAX_COSINE_DISTANCE must be within [0, 2]")


def semantic_search(query, top_k=5):
    if not 1 <= top_k <= 20:
        raise ValueError("top_k must be between 1 and 20")

    db = SessionLocal()
    try:
        query_embedding = generate_embedding(query)
        query_embedding_str = "[" + ",".join(map(str, query_embedding)) + "]"
        params = {
            "query_embedding": query_embedding_str,
            "top_k": top_k,
            "max_distance": MAX_COSINE_DISTANCE,
        }
        try:
            sql = text("""
                SELECT id AS chunk_id,
                       content,
                       COALESCE(d.file_name, kc.source) AS source,
                       kc.embedding <=> CAST(:query_embedding AS vector) AS distance,
                       kc.document_id,
                       kc.chunk_index,
                       kc.page_number
                FROM knowledge_chunks AS kc
                LEFT JOIN documents AS d ON d.id = kc.document_id
                WHERE kc.embedding IS NOT NULL
                  AND (kc.document_id IS NULL OR d.id IS NOT NULL)
                  AND kc.embedding <=> CAST(:query_embedding AS vector) <= :max_distance
                ORDER BY distance
                LIMIT :top_k
            """)
            return db.execute(sql, params).fetchall()
        except ProgrammingError:
            # Until the additive registry migration is approved, retain the
            # historical endpoint against its original three-column table.
            db.rollback()
            sql = text("""
                SELECT id AS chunk_id,
                       content,
                       source,
                       embedding <=> CAST(:query_embedding AS vector) AS distance,
                       NULL::integer AS document_id,
                       NULL::integer AS chunk_index,
                       NULL::integer AS page_number
                FROM knowledge_chunks
                WHERE embedding IS NOT NULL
                  AND embedding <=> CAST(:query_embedding AS vector) <= :max_distance
                ORDER BY distance
                LIMIT :top_k
            """)
            return db.execute(sql, params).fetchall()
    finally:
        db.close()
