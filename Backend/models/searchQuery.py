from typing import Literal
from pydantic import BaseModel, Field

class SearchQuery(BaseModel):
    query : str = Field(... ,
                        min_length=5)
    top_k: int = Field(default=5, ge=1, le=20)
    source_scope: Literal["all", "structured", "documents"] = "all"
