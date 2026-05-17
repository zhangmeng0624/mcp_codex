from typing import Any, Dict, List, Optional

import httpx

from .config import Settings
from .models import DocumentDetail, DocumentSummary, DocumentVersion


class CloudDocsAPIError(RuntimeError):
    """Raised when the cloud document OpenAPI returns an error."""


class CloudDocsClient:
    """Thin client over the existing cloud document OpenAPI.

    Update endpoint paths and field mappings in this file to match the real
    cloud document platform. The MCP layer should stay business-semantic.
    """

    def __init__(self, settings: Settings):
        self._settings = settings
        self._client = httpx.AsyncClient(
            base_url=str(settings.api_base_url).rstrip("/"),
            timeout=settings.api_timeout_seconds,
            headers=self._build_headers(settings),
        )

    async def close(self) -> None:
        await self._client.aclose()

    async def search_documents(
        self,
        query: str,
        space_id: Optional[str] = None,
        tags: Optional[List[str]] = None,
        limit: int = 10,
    ) -> List[DocumentSummary]:
        params: Dict[str, Any] = {"q": query, "limit": limit}
        if space_id:
            params["space_id"] = space_id
        if tags:
            params["tags"] = ",".join(tags)

        payload = await self._request("GET", "/documents", params=params)
        items = payload.get("items", payload if isinstance(payload, list) else [])
        return [self._to_document_summary(item) for item in items]

    async def get_document(self, document_id: str, include_content: bool = True) -> DocumentDetail:
        payload = await self._request(
            "GET",
            f"/documents/{document_id}",
            params={"include_content": str(include_content).lower()},
        )
        return self._to_document_detail(payload)

    async def create_document(
        self,
        title: str,
        content: str,
        space_id: Optional[str] = None,
        tags: Optional[List[str]] = None,
        content_format: str = "markdown",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> DocumentDetail:
        payload = await self._request(
            "POST",
            "/documents",
            json={
                "title": title,
                "content": content,
                "space_id": space_id,
                "tags": tags or [],
                "content_format": content_format,
                "metadata": metadata or {},
            },
        )
        return self._to_document_detail(payload)

    async def update_document(
        self,
        document_id: str,
        title: Optional[str] = None,
        content: Optional[str] = None,
        tags: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> DocumentDetail:
        body = self._drop_none(
            {
                "title": title,
                "content": content,
                "tags": tags,
                "metadata": metadata,
            }
        )
        payload = await self._request("PATCH", f"/documents/{document_id}", json=body)
        return self._to_document_detail(payload)

    async def append_document_content(
        self,
        document_id: str,
        content: str,
        separator: str = "\n\n",
    ) -> DocumentDetail:
        payload = await self._request(
            "POST",
            f"/documents/{document_id}/append",
            json={"content": content, "separator": separator},
        )
        return self._to_document_detail(payload)

    async def delete_document(self, document_id: str) -> None:
        await self._request("DELETE", f"/documents/{document_id}")

    async def list_document_versions(self, document_id: str, limit: int = 10) -> List[DocumentVersion]:
        payload = await self._request(
            "GET",
            f"/documents/{document_id}/versions",
            params={"limit": limit},
        )
        items = payload.get("items", payload if isinstance(payload, list) else [])
        return [
            DocumentVersion(
                id=str(item.get("id", item.get("version_id", ""))),
                document_id=str(item.get("document_id", document_id)),
                created_at=item.get("created_at") or item.get("createdAt"),
                author=item.get("author") or item.get("created_by"),
                summary=item.get("summary") or item.get("description"),
            )
            for item in items
        ]

    async def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        response = await self._client.request(method, path, **kwargs)
        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            detail = self._extract_error(response)
            raise CloudDocsAPIError(f"{method} {path} failed: {detail}") from exc

        if response.status_code == 204:
            return {}
        if not response.content:
            return {}
        return response.json()

    def _build_headers(self, settings: Settings) -> Dict[str, str]:
        headers = {"Accept": "application/json", "Content-Type": "application/json"}
        if settings.api_token:
            value = settings.api_token
            if settings.api_auth_scheme:
                value = f"{settings.api_auth_scheme} {value}"
            headers[settings.api_auth_header] = value
        return headers

    def _extract_error(self, response: httpx.Response) -> str:
        try:
            payload = response.json()
        except ValueError:
            return response.text[:500]
        return str(payload.get("message") or payload.get("error") or payload)

    def _to_document_summary(self, item: Dict[str, Any]) -> DocumentSummary:
        return DocumentSummary(
            id=str(item.get("id", item.get("document_id", ""))),
            title=str(item.get("title", "")),
            space_id=item.get("space_id") or item.get("spaceId"),
            updated_at=item.get("updated_at") or item.get("updatedAt"),
            snippet=item.get("snippet") or item.get("summary"),
            url=item.get("url") or item.get("web_url"),
            tags=item.get("tags") or [],
        )

    def _to_document_detail(self, item: Dict[str, Any]) -> DocumentDetail:
        summary = self._to_document_summary(item)
        return DocumentDetail(
            **summary.model_dump(),
            content=item.get("content") or item.get("body"),
            content_format=item.get("content_format") or item.get("format") or "markdown",
            metadata=item.get("metadata") or {},
        )

    def _drop_none(self, value: Dict[str, Any]) -> Dict[str, Any]:
        return {key: item for key, item in value.items() if item is not None}
