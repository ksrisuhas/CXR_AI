from pydantic import BaseModel, Field
from typing import List, Optional
from typing import Literal


class EntryResponse(BaseModel):

    id: int = Field(...)

    title: str = Field(
        ...,
        min_length=5,
        max_length=200,
        description="Title of entry"
    )

    category: str = Field(
        ...,
        description="Category of problem"
    )

    problem: str = Field(
        ...,
        min_length=10,
        description="The issue raised"
    )

    solution: str = Field(
        ...,
        min_length=20,
        description="Solution provided"
    )

    codeSnippet: str = ""

    tags: List[str] = Field(
        default_factory=list
    )
    
    gen_answer: str = Field(
        default= "Answer"
    )
    class Config:
        from_attributes = True


class RAGResponse(BaseModel):

    question: str = Field(...)

    answer: str = Field(...)
    status: str = Field(default="answered")


class SourceCitation(BaseModel):
    source_id: str
    source_type: Literal["structured", "document"]
    title: str = ""
    file_name: Optional[str] = None
    page_number: Optional[int] = None
    chunk_index: Optional[int] = None
    excerpt: str
    distance: float
    rank: int

    # sources_count: int = Field(..., ge=0)

    # retrieved_context: List[str] = Field(default_factory=list)


class SearchResponse(BaseModel):

    results: List[EntryResponse] = Field(default_factory=list)

    rag_response: RAGResponse = Field(...)
    sources: List[SourceCitation] = Field(default_factory=list)
    document_search_status: str = Field(default="available")
