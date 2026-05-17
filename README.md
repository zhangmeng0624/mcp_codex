# Cloud Docs MCP Server

这是一个基于 Python 的 MCP 服务骨架，用来把已有云文档 OpenAPI 的增删改查能力封装成更适合大模型调用的工具。

它不会改变原有 OpenAPI，而是在其上增加一层面向 AI 场景的语义适配：

- 将底层接口参数整理成清晰、稳定的工具入参
- 将接口返回压缩成适合大模型阅读和继续决策的结构
- 为搜索、读取、创建、更新、删除、追加内容等常见文档操作提供 MCP tools
- 统一认证、错误处理、超时和返回格式

## 快速开始

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -e .
copy .env.example .env
```

编辑 `.env`，填入你们已有云文档 OpenAPI 的地址和认证信息。

本地启动：

```bash
cloud-docs-mcp
```

默认监听：

```text
http://localhost:8000/mcp
```

MCP 客户端配置示例：

```json
{
  "mcpServers": {
    "cloud-docs": {
      "url": "http://localhost:8000/mcp",
      "transport": "streamable-http",
      "env": {
        "CLOUD_DOCS_API_BASE_URL": "https://api.example.com",
        "CLOUD_DOCS_API_TOKEN": "your-token"
      }
    }
  }
}
```

如果 MCP 客户端不支持在 `streamable-http` 服务配置里传 `env`，请在服务启动环境中配置 `.env` 或环境变量。

## 独立部署

Docker 启动：

```bash
docker build -t cloud-docs-mcp .
docker run --env-file .env -p 8000:8000 cloud-docs-mcp
```

Docker Compose：

```bash
docker compose up --build
```

服务地址：

```text
http://<host>:8000/mcp
```

可通过环境变量调整监听参数：

- `CLOUD_DOCS_MCP_HOST`
- `CLOUD_DOCS_MCP_PORT`
- `CLOUD_DOCS_MCP_PATH`
- `CLOUD_DOCS_MCP_STATELESS_HTTP`
- `CLOUD_DOCS_MCP_JSON_RESPONSE`

## 工具列表

- `search_documents`: 按关键词、空间、标签搜索文档
- `get_document`: 读取文档详情和正文
- `create_document`: 创建文档
- `update_document`: 更新标题、正文或元数据
- `append_document_content`: 向文档追加内容
- `delete_document`: 删除文档
- `list_document_versions`: 查询文档版本

## 适配真实 OpenAPI

默认路径集中在 [src/cloud_docs_mcp/openapi_client.py](src/cloud_docs_mcp/openapi_client.py)。

如果你们的接口路径、字段名、认证头不同，优先修改：

- `CloudDocsClient.search_documents`
- `CloudDocsClient.get_document`
- `CloudDocsClient.create_document`
- `CloudDocsClient.update_document`
- `CloudDocsClient.append_document_content`
- `CloudDocsClient.delete_document`
- `CloudDocsClient.list_document_versions`

## 环境变量

见 [.env.example](.env.example)。
