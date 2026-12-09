from fastapi import FastAPI
from pydantic import BaseModel, Field

try:
    from .search import semantic_search
except ImportError:  # pragma: no cover - direct script compatibility
    from search import semantic_search

app = FastAPI()

class SearchRequest(BaseModel):

    query: str = Field(min_length=5)
    top_k: int = Field(default=5, ge=1, le=20)

@app.post("/semantic-search")

def search(request: SearchRequest):

    results = semantic_search(
        request.query,
        request.top_k,
    )

    response = []

    for result in results:

        response.append({

            "content": result.content,

            "source": result.source,

            "distance": float(result.distance),
            "chunk_id": result.chunk_id,
            "document_id": result.document_id,
            "chunk_index": result.chunk_index,
            "page_number": result.page_number,

        })

    return {
        "results": response
    }
