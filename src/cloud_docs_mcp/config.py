from functools import lru_cache
from typing import Optional

from dotenv import load_dotenv
from pydantic import Field, HttpUrl
from pydantic_settings import BaseSettings, SettingsConfigDict


load_dotenv()


class Settings(BaseSettings):
    """Runtime configuration for the cloud document MCP server."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    api_base_url: HttpUrl = Field(alias="CLOUD_DOCS_API_BASE_URL")
    api_token: Optional[str] = Field(default=None, alias="CLOUD_DOCS_API_TOKEN")
    api_timeout_seconds: float = Field(default=20, alias="CLOUD_DOCS_API_TIMEOUT_SECONDS")
    api_auth_header: str = Field(default="Authorization", alias="CLOUD_DOCS_API_AUTH_HEADER")
    api_auth_scheme: str = Field(default="Bearer", alias="CLOUD_DOCS_API_AUTH_SCHEME")
    mcp_name: str = Field(default="cloud-docs-mcp", alias="CLOUD_DOCS_MCP_NAME")
    mcp_host: str = Field(default="0.0.0.0", alias="CLOUD_DOCS_MCP_HOST")
    mcp_port: int = Field(default=8000, alias="CLOUD_DOCS_MCP_PORT")
    mcp_path: str = Field(default="/mcp", alias="CLOUD_DOCS_MCP_PATH")
    mcp_stateless_http: bool = Field(default=True, alias="CLOUD_DOCS_MCP_STATELESS_HTTP")
    mcp_json_response: bool = Field(default=True, alias="CLOUD_DOCS_MCP_JSON_RESPONSE")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
