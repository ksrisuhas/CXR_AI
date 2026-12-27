import re

from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.exc import ProgrammingError, SQLAlchemyError
from Backend.models.kbEntry import Entry
from Backend.database.connection import SessionLocal
from Backend.models.kbEntry_db import Entry_Model
from Backend.models.searchQuery import SearchQuery
from sqlalchemy.orm import Session
from sqlalchemy import Text, cast, or_
from sqlalchemy.exc import IntegrityError
from Backend.semantic_search_engine.app.embedder import generate_embedding
from Backend.models.response import EntryResponse, SearchResponse
from Backend.semantic_search_engine.app.models import DocumentRecord, KnowledgeChunk
from Backend.semantic_search_engine.app.retrieval_config import max_cosine_distance
from Backend.rag_response_engine.rag.retrieval import fuse_candidates
from Backend.rag_response_engine.rag.rag_pipeline import run_rag

app = FastAPI()
# Schema setup is deliberately explicit. Importing the API must never migrate
# or create objects on the shared PostgreSQL server.
# pgvector cosine distance is in [0, 2], with lower values more similar.
# This provisional default should be calibrated with labelled queries.
MAX_COSINE_DISTANCE = max_cosine_distance()
LEXICAL_STOP_WORDS = {
    "about", "after", "again", "being", "does", "from", "have", "how",
    "into", "much", "what", "when", "where", "which", "with", "would",
    "project", "system", "document", "documents", "report", "reports",
}


def lexical_search_terms(query):
    """Return distinctive terms for a fallback when vector search has no hits."""
    return sorted({
        term.casefold()
        for term in re.findall(r"[\w-]+", query)
        if len(term) >= 5 and term.casefold() not in LEXICAL_STOP_WORDS
    })

def db_con():
    db  = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def structured_filter(field, value):
    """Build a literal substring filter for an allowed structured field."""
    column = getattr(Entry_Model, field)
    if field == "tags":
        column = cast(column, Text)
    return column.icontains(value.strip(), autoescape=True)


def sort_structured_entries(entries, order):
    if order == "title":
        return sorted(entries, key=lambda entry: (entry.title.casefold(), entry.id))
    if order in ("newest", "oldest"):
        # The existing table has no creation timestamp. ID order is the
        # available approximation of insertion order.
        return sorted(entries, key=lambda entry: entry.id, reverse=order == "newest")
    return entries

@app.get("/")
def greet():
    return "Welcome to CXR's LLM"

@app.get("/query",response_model=list[EntryResponse])
def fetch(db:Session = Depends(db_con)):
    db_prod = db.query(Entry_Model).all()
    return db_prod
    
@app.get("/query/{id}",response_model=EntryResponse)
def fetch_query(id:int,db:Session = Depends(db_con)):
    searchRes = db.query(Entry_Model).filter(Entry_Model.id == id).first()
    if(searchRes):
        return searchRes
    else:
        raise HTTPException(
            status_code=404,
            detail="Entry not found"
        )


@app.post("/query",response_model=EntryResponse)
def add_kb(entry:Entry,db:Session = Depends(db_con)):
    try:
        db_entry = Entry_Model(**entry.model_dump())
        search_text = f"{entry.title} {entry.problem}" 
        db_entry.embedding = generate_embedding(search_text)
        db.add(db_entry)
        db.commit()
        db.refresh(db_entry)
        return db_entry
    
    except IntegrityError as e :
        db.rollback()
        raise HTTPException(status_code = 500,
                            detail = str(e.orig)
                            )

@app.put("/query/{id}",response_model=EntryResponse)
def update_kb(id:int,entry:Entry,db:Session = Depends(db_con)):
    searchRes = db.query(Entry_Model).filter(Entry_Model.id == id).first()
    if searchRes:
        searchRes.title = entry.title
        searchRes.category = entry.category
        searchRes.problem = entry.problem
        searchRes.solution= entry.solution
        searchRes.codeSnippet= entry.codeSnippet
        searchRes.tags= entry.tags
        search_text = f"{entry.title} {entry.problem}" 
        searchRes.embedding = generate_embedding(search_text)
        db.commit()
        db.refresh(searchRes)
        return searchRes
    else:
        raise HTTPException(
            status_code=404,
            detail="Entry not found"
        )

@app.delete("/query/{id}")
def delete_query(id:int , db: Session = Depends(db_con)):
    db_entry = db.query(Entry_Model).filter(Entry_Model.id == id).first()
    if db_entry:
        db.delete(db_entry)
        db.commit()
        return {"message":"Entry deleted"}
    else:
        raise HTTPException(
            status_code=404,
            detail="Entry not found"
        )

@app.post("/search",response_model=SearchResponse)
def sem_search(search_query: SearchQuery, db:Session = Depends(db_con)):
    try:
        query_embedding = generate_embedding(search_query.query)
        structured_rows = []
        document_rows = []
        document_search_status = "available"

        if search_query.source_scope in ("all", "structured"):
            structured_query = db.query(
                Entry_Model,
                Entry_Model.embedding.cosine_distance(query_embedding).label("distance"),
            ).filter(Entry_Model.embedding.is_not(None))
            if search_query.filter_field:
                structured_query = structured_query.filter(
                    structured_filter(search_query.filter_field, search_query.filter_value)
                )
            retrieved_structured_rows = structured_query.order_by("distance").limit(search_query.top_k).all()
            structured_rows = [row for row in retrieved_structured_rows if float(row[1]) <= MAX_COSINE_DISTANCE]

        if search_query.source_scope in ("all", "documents"):
            try:
                distance = KnowledgeChunk.embedding.cosine_distance(query_embedding)
                document_query = db.query(
                    KnowledgeChunk,
                    DocumentRecord,
                    distance.label("distance"),
                ).join(DocumentRecord, KnowledgeChunk.document_id == DocumentRecord.id).filter(
                    KnowledgeChunk.embedding.is_not(None),
                    KnowledgeChunk.document_id.is_not(None),
                )
                semantic_document_rows = document_query.filter(
                    distance <= MAX_COSINE_DISTANCE
                ).order_by("distance").limit(search_query.top_k).all()
                semantic_document_rows = [
                    row for row in semantic_document_rows
                    if float(row[2]) <= MAX_COSINE_DISTANCE
                ]

                terms = lexical_search_terms(search_query.query)
                title_filters = [
                    DocumentRecord.file_name.ilike(f"%{term}%")
                    for term in terms
                ]
                title_document_rows = (
                    document_query.filter(or_(*title_filters))
                    .order_by("distance").limit(search_query.top_k).all()
                    if title_filters else []
                )
                title_document_rows = [
                    row for row in title_document_rows
                    if any(term in (getattr(row[1], "file_name", "") or "").casefold() for term in terms)
                ]

                if title_document_rows:
                    # An exact title term is strong evidence. Keep these rows
                    # ahead of unrelated vector neighbors in the fused context.
                    retrieved_document_rows = title_document_rows + semantic_document_rows
                elif semantic_document_rows:
                    retrieved_document_rows = semantic_document_rows
                else:
                    content_filters = [
                        KnowledgeChunk.content.ilike(f"%{term}%")
                        for term in terms
                    ]
                    retrieved_document_rows = (
                        document_query.filter(or_(*content_filters))
                        .order_by("distance").limit(search_query.top_k).all()
                        if content_filters else []
                    )
                    retrieved_document_rows = [
                        row for row in retrieved_document_rows
                        if float(row[2]) <= MAX_COSINE_DISTANCE
                    ]

                seen_document_chunks = set()
                document_rows = []
                for row in retrieved_document_rows:
                    chunk_key = getattr(row[0], "id", id(row[0]))
                    if chunk_key not in seen_document_chunks:
                        seen_document_chunks.add(chunk_key)
                        document_rows.append(row)
                document_rows = document_rows[:search_query.top_k]
            except ProgrammingError:
                # Before the approved registry migration, keep the existing
                # structured search path working and identify the missing feature.
                db.rollback()
                document_rows = []
                document_search_status = "schema_migration_required"

        candidates = []
        for rank, (entry, distance) in enumerate(structured_rows, start=1):
            excerpt = (
                f"Problem: {entry.problem}\nSolution: {entry.solution}\n"
                f"Code: {entry.codeSnippet or ''}\nTags: {', '.join(entry.tags or [])}"
            )
            candidates.append({
                "source_id": f"structured:{entry.id}", "source_type": "structured",
                "title": entry.title, "file_name": None, "page_number": None,
                "chunk_index": None, "excerpt": excerpt[:1600],
                "distance": float(distance), "source_rank": rank,
            })

        for rank, (chunk, document, distance) in enumerate(document_rows, start=1):
            candidates.append({
                "source_id": f"document:{document.id}:{chunk.chunk_index}",
                "source_type": "document", "title": document.file_name,
                "file_name": document.file_name, "page_number": chunk.page_number,
                "chunk_index": chunk.chunk_index, "excerpt": (chunk.content or "")[:1600],
                "distance": float(distance), "source_rank": rank,
            })

        # Reciprocal rank fusion avoids treating cosine distances from separate
        # corpora as if their score scales were calibrated against each other.
        sources, contexts = fuse_candidates(candidates, search_query.top_k)

        rag_response = run_rag(search_query.query, contexts)
        retrieved_entries = sort_structured_entries(
            [entry for entry, _ in structured_rows], search_query.result_sort
        )
        if rag_response.get("status") == "insufficient_evidence":
            # Do not present unrelated nearest neighbours as supporting evidence.
            retrieved_entries = []
            sources = []
        return {
            "results": retrieved_entries,
            "rag_response": rag_response,
            "sources": sources,
            "document_search_status": document_search_status,
        }
    except SQLAlchemyError as error:
        db.rollback()
        raise HTTPException(status_code=503, detail="Knowledge database is unavailable or needs the approved schema migration") from error
    except (ConnectionError, TimeoutError) as error:
        raise HTTPException(status_code=503, detail="Local answer service is unavailable") from error
