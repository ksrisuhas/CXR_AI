from typing import Literal
from pydantic import BaseModel, Field, field_validator, model_validator

class SearchQuery(BaseModel):
    query : str = Field(... ,
                        min_length=5)
    top_k: int = Field(default=5, ge=1, le=20)
    source_scope: Literal["all", "structured", "documents"] = "all"
    filter_field: Literal["title", "category", "tags", "problem", "solution"] | None = None
    filter_value: str | None = Field(default=None, max_length=200)
    result_sort: Literal["relevance", "newest", "oldest", "title"] = "relevance"

    @field_validator("filter_field", mode="before")
    @classmethod
    def empty_filter_is_none(cls, value):
        return None if value == "" else value

    @model_validator(mode="after")
    def validate_filter(self):
        if self.filter_field and not (self.filter_value or "").strip():
            raise ValueError("filter_value is required when filter_field is set")
        return self
