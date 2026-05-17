# OpenAPI 适配说明

当前 MCP 服务假设已有云文档 OpenAPI 提供以下资源形态：

| 能力 | 默认方法与路径 |
| --- | --- |
| 搜索文档 | `GET /documents?q=...` |
| 读取文档 | `GET /documents/{document_id}` |
| 创建文档 | `POST /documents` |
| 更新文档 | `PATCH /documents/{document_id}` |
| 追加正文 | `POST /documents/{document_id}/append` |
| 删除文档 | `DELETE /documents/{document_id}` |
| 查询版本 | `GET /documents/{document_id}/versions` |

如果现有 OpenAPI 路径不同，只需要调整 `src/cloud_docs_mcp/openapi_client.py` 中对应方法的 path 和字段映射。

## 认证

默认认证头：

```http
Authorization: Bearer <CLOUD_DOCS_API_TOKEN>
```

可通过环境变量调整：

- `CLOUD_DOCS_API_AUTH_HEADER`
- `CLOUD_DOCS_API_AUTH_SCHEME`

如果你们使用签名、AK/SK、Cookie 或内部网关鉴权，建议只改 `CloudDocsClient._build_headers`，不要把认证逻辑散落到各个工具函数里。

## 面向 AI 的封装原则

MCP 工具层应保持业务语义清晰，例如 `search_documents`、`append_document_content`，而不是暴露 `GET /documents` 这类 HTTP 细节。

OpenAPI 客户端层负责兼容真实接口：

- 字段名转换，如 `document_id` 和 `id`
- 分页或 `items` 包装
- 错误信息提取
- 认证头和超时

这样后续接口变更时，大模型看到的工具契约可以尽量稳定。

## MCP 传输协议

服务使用 `streamable-http` 协议，默认地址：

```text
http://localhost:8000/mcp
```

默认开启：

- `stateless_http=true`：更适合独立服务部署和水平扩容
- `json_response=true`：返回 JSON 响应，方便网关、日志和调试

如果部署到云环境，可将该 HTTP 服务放在 API Gateway、Ingress、Nginx 或内部服务网格之后。注意把 MCP endpoint 的完整路径暴露给客户端，例如 `https://mcp.example.com/mcp`。
