import os

from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.exc import ProgrammingError, SQLAlchemyError
from Backend.models.kbEntry import Entry
from Backend.database.connection import SessionLocal
from Backend.models.kbEntry_db import Entry_Model
from Backend.models.searchQuery import SearchQuery
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from Backend.semantic_search_engine.app.embedder import generate_embedding
from Backend.models.response import EntryResponse, SearchResponse
from Backend.semantic_search_engine.app.models import DocumentRecord, KnowledgeChunk
from Backend.rag_response_engine.rag.retrieval import fuse_candidates
from Backend.rag_response_engine.rag.rag_pipeline import run_rag

app = FastAPI()
# Schema setup is deliberately explicit. Importing the API must never migrate
# or create objects on the shared PostgreSQL server.
# pgvector cosine distance is in [0, 2], with lower values more similar.
# This provisional default should be calibrated with labelled queries.
MAX_COSINE_DISTANCE = float(os.getenv("RETRIEVAL_MAX_COSINE_DISTANCE", "1.0"))
if not 0.0 <= MAX_COSINE_DISTANCE <= 2.0:
    raise ValueError("RETRIEVAL_MAX_COSINE_DISTANCE must be within [0, 2]")

def db_con():
    db  = SessionLocal()
    try:
        yield db
    finally:
        db.close()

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
            retrieved_structured_rows = db.query(
                Entry_Model,
                Entry_Model.embedding.cosine_distance(query_embedding).label("distance"),
            ).filter(Entry_Model.embedding.is_not(None)).order_by("distance").limit(search_query.top_k).all()
            structured_rows = [row for row in retrieved_structured_rows if float(row[1]) <= MAX_COSINE_DISTANCE]

        if search_query.source_scope in ("all", "documents"):
            try:
                retrieved_document_rows = db.query(
                    KnowledgeChunk,
                    DocumentRecord,
                    KnowledgeChunk.embedding.cosine_distance(query_embedding).label("distance"),
                ).join(DocumentRecord, KnowledgeChunk.document_id == DocumentRecord.id).filter(
                    KnowledgeChunk.embedding.is_not(None),
                    KnowledgeChunk.document_id.is_not(None),
                ).order_by("distance").limit(search_query.top_k).all()
                document_rows = [row for row in retrieved_document_rows if float(row[2]) <= MAX_COSINE_DISTANCE]
            except ProgrammingError:
                # Before the approved registry migration, keep the existing
                # structured search path working and identify the missing feature.
                db.rollback()
                document_rows = []
                document_search_status = "schema_migration_required"

        candidates = []
        retrieved_entries = []
        for rank, (entry, distance) in enumerate(structured_rows, start=1):
            if len(retrieved_entries) < 2:
                retrieved_entries.append(entry)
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
