from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class DocumentSummary(BaseModel):
    id: str
    title: str
    space_id: Optional[str] = None
    updated_at: Optional[str] = None
    snippet: Optional[str] = None
    url: Optional[str] = None
    tags: List[str] = Field(default_factory=list)


class DocumentDetail(DocumentSummary):
    content: Optional[str] = None
    content_format: str = "markdown"
    metadata: Dict[str, Any] = Field(default_factory=dict)


class DocumentVersion(BaseModel):
    id: str
    document_id: str
    created_at: Optional[str] = None
    author: Optional[str] = None
    summary: Optional[str] = None


class ToolResult(BaseModel):
    ok: bool
    message: str
    data: Any = None
