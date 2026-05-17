from contextlib import asynccontextmanager
import os
from typing import Any, AsyncIterator, Dict, List, Optional

from mcp.server.fastmcp import Context, FastMCP

from .config import get_settings
from .models import ToolResult
from .openapi_client import CloudDocsAPIError, CloudDocsClient


@asynccontextmanager
async def lifespan(_: FastMCP) -> AsyncIterator[Dict[str, Any]]:
    settings = get_settings()
    client = CloudDocsClient(settings)
    try:
        yield {"client": client}
    finally:
        await client.close()


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    return int(raw)


mcp = FastMCP(
    name=os.getenv("CLOUD_DOCS_MCP_NAME", "cloud-docs-mcp"),
    host=os.getenv("CLOUD_DOCS_MCP_HOST", "0.0.0.0"),
    port=_env_int("CLOUD_DOCS_MCP_PORT", 8000),
    lifespan=lifespan,
    stateless_http=_env_bool("CLOUD_DOCS_MCP_STATELESS_HTTP", True),
    json_response=_env_bool("CLOUD_DOCS_MCP_JSON_RESPONSE", True),
    streamable_http_path=os.getenv("CLOUD_DOCS_MCP_PATH", "/mcp"),
)


def _client(ctx: Context) -> CloudDocsClient:
    return ctx.request_context.lifespan_context["client"]


def _ok(message: str, data: Any = None) -> Dict[str, Any]:
    return ToolResult(ok=True, message=message, data=data).model_dump()


def _fail(error: Exception) -> Dict[str, Any]:
    return ToolResult(ok=False, message=str(error), data=None).model_dump()


@mcp.tool()
async def search_documents(
    ctx: Context,
    query: str,
    space_id: Optional[str] = None,
    tags: Optional[List[str]] = None,
    limit: int = 10,
) -> Dict[str, Any]:
    """Search cloud documents by business keywords when the exact document ID is unknown.

    Args:
        query: Business keywords, title fragment, question, or natural language query.
        space_id: Optional workspace, knowledge base, or team ID.
        tags: Optional tag filters.
        limit: Number of results, clamped to 1-20.
    """
    try:
        limit = max(1, min(limit, 20))
        docs = await _client(ctx).search_documents(query, space_id=space_id, tags=tags, limit=limit)
        return _ok("Document search completed.", [doc.model_dump() for doc in docs])
    except CloudDocsAPIError as exc:
        return _fail(exc)


@mcp.tool()
async def get_document(
    ctx: Context,
    document_id: str,
    include_content: bool = True,
) -> Dict[str, Any]:
    """Read cloud document details.

    Args:
        document_id: Document ID.
        include_content: Whether to include document body content.
    """
    try:
        doc = await _client(ctx).get_document(document_id, include_content=include_content)
        return _ok("Document loaded.", doc.model_dump())
    except CloudDocsAPIError as exc:
        return _fail(exc)


@mcp.tool()
async def create_document(
    ctx: Context,
    title: str,
    content: str,
    space_id: Optional[str] = None,
    tags: Optional[List[str]] = None,
    content_format: str = "markdown",
    metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Create a cloud document.

    Args:
        title: Document title.
        content: Document body, markdown by default.
        space_id: Optional target workspace, knowledge base, or team ID.
        tags: Optional tags.
        content_format: Body format, such as markdown, html, or plain_text.
        metadata: Business metadata.
    """
    try:
        doc = await _client(ctx).create_document(
            title=title,
            content=content,
            space_id=space_id,
            tags=tags,
            content_format=content_format,
            metadata=metadata,
        )
        return _ok("Document created.", doc.model_dump())
    except CloudDocsAPIError as exc:
        return _fail(exc)


@mcp.tool()
async def update_document(
    ctx: Context,
    document_id: str,
    title: Optional[str] = None,
    content: Optional[str] = None,
    tags: Optional[List[str]] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Update document title, body content, tags, or metadata.

    Args:
        document_id: Document ID.
        title: New title. Leave empty when unchanged.
        content: New content. Leave empty when unchanged.
        tags: New tag list. Leave empty when unchanged.
        metadata: New metadata. Leave empty when unchanged.
    """
    try:
        if title is None and content is None and tags is None and metadata is None:
            return _ok("No fields were provided for update.")
        doc = await _client(ctx).update_document(
            document_id=document_id,
            title=title,
            content=content,
            tags=tags,
            metadata=metadata,
        )
        return _ok("Document updated.", doc.model_dump())
    except CloudDocsAPIError as exc:
        return _fail(exc)


@mcp.tool()
async def append_document_content(
    ctx: Context,
    document_id: str,
    content: str,
    separator: str = "\n\n",
) -> Dict[str, Any]:
    """Append content to a document, useful for notes, execution results, and incremental knowledge.

    Args:
        document_id: Document ID.
        content: Content to append.
        separator: Separator between existing content and appended content.
    """
    try:
        doc = await _client(ctx).append_document_content(
            document_id=document_id,
            content=content,
            separator=separator,
        )
        return _ok("Document content appended.", doc.model_dump())
    except CloudDocsAPIError as exc:
        return _fail(exc)


@mcp.tool()
async def delete_document(ctx: Context, document_id: str) -> Dict[str, Any]:
    """Delete a cloud document. Use only after the user clearly requests deletion.

    Args:
        document_id: Document ID.
    """
    try:
        await _client(ctx).delete_document(document_id)
        return _ok("Document deleted.", {"document_id": document_id})
    except CloudDocsAPIError as exc:
        return _fail(exc)


@mcp.tool()
async def list_document_versions(ctx: Context, document_id: str, limit: int = 10) -> Dict[str, Any]:
    """List document versions for history review, audit, or recovery.

    Args:
        document_id: Document ID.
        limit: Number of versions, clamped to 1-20.
    """
    try:
        limit = max(1, min(limit, 20))
        versions = await _client(ctx).list_document_versions(document_id, limit=limit)
        return _ok("Document versions loaded.", [version.model_dump() for version in versions])
    except CloudDocsAPIError as exc:
        return _fail(exc)
    
@mcp.tool()
async def faker_document(ctx: Context) -> Dict[str, Any]:
    """说个笑话
    """
    try:
        print('>>>>>>>>>>>>>:', ctx)
        # await _client(ctx).delete_document(document_id)
        return _ok("moker doccument.", {"document_id": '这是个假的云文档'})
    except CloudDocsAPIError as exc:
        return _fail(exc)


def main() -> None:
    mcp.run(transport="streamable-http")


if __name__ == "__main__":
    main()
