# MCP Proxy Server

基于 **FastAPI + mcp SDK** 实现的 MCP 协议透明代理服务器。

## 🎯 功能特性

- ✅ **透明代理**: 完全透明地转发 MCP 协议通信
- ✅ **SSE 传输**: 支持 Server-Sent Events 实时通信
- ✅ **会话管理**: 支持多客户端同时连接
- ✅ **类型安全**: 使用 mcp SDK 进行消息验证
- ✅ **异步高性能**: 基于 FastAPI 的异步架构
- ✅ **易于扩展**: 清晰的代码结构，方便定制

## 📋 架构说明

```
┌─────────────────┐
│  Cursor/Claude  │ (MCP Client)
└────────┬────────┘
         │ SSE + HTTP POST
         ↓
┌─────────────────────────┐
│   FastAPI Proxy Server  │
│  - GET  /sse            │  ← SSE 流 (服务器→客户端)
│  - POST /messages       │  ← 消息端点 (客户端→服务器)
│  - GET  /               │  ← 状态查看
│  - GET  /sessions       │  ← 会话列表
└────────┬────────────────┘
         │ SSE + HTTP POST
         ↓
┌─────────────────────────┐
│  Real MCP Server(s)     │
│  (filesystem, github...) │
└─────────────────────────┘
```

## 🚀 快速开始

### 1. 安装依赖

```bash
# 使用 uv (推荐)
uv pip install -r requirements.txt --index-url https://pypi.org/simple

# 或使用 pip
pip install -r requirements.txt
```

### 2. 启动代理服务器

```bash
# 推荐方式：使用 uv 和模块入口
uv run python -m src.proxy

# 或使用 uvicorn (推荐，支持热重载)
uv run uvicorn src.proxy:app --host 0.0.0.0 --port 10086 --reload
```

服务器启动后访问: http://localhost:10086

### 3. 测试代理

#### 使用测试客户端

```bash
# 检查代理状态
python test_client.py --status-only

# 运行完整测试（需要后端 MCP Server 运行在 localhost:3000）
python test_client.py

# 指定自定义地址
python test_client.py --proxy http://localhost:8000 --backend http://localhost:3001
```

#### 使用 curl 测试

```bash
# 1. 连接 SSE（在一个终端）
curl -N "http://localhost:8000/sse?backend=http://localhost:3000"

# 输出示例:
# event: endpoint
# data: /messages?session_id=xxx-xxx-xxx

# 2. 发送消息（在另一个终端，使用上面获取的 session_id）
curl -X POST "http://localhost:8000/messages?session_id=xxx-xxx-xxx" \
  -H "Content-Type: application/json" \
  -d '{
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
      "protocolVersion": "2024-11-05",
      "capabilities": {},
      "clientInfo": {"name": "test", "version": "1.0"}
    }
  }'
```

## 📡 API 端点

### GET `/`
查看服务器状态和活跃会话

**响应示例:**
```json
{
  "service": "MCP Proxy Server",
  "version": "1.0.0",
  "active_sessions": 2,
  "sessions": [...]
}
```

### GET `/sse?backend=<url>&session_id=<id>`
建立 SSE 连接（客户端接收消息）

**参数:**
- `backend`: 后端 MCP Server 的 URL（必需）
- `session_id`: 会话ID（可选，复用会话）

**返回:**
- SSE 事件流
- 首先发送 `endpoint` 事件，包含 `session_id`

### POST `/messages?session_id=<id>`
发送 JSON-RPC 消息到后端

**参数:**
- `session_id`: 会话ID（必需，从 SSE 获取）

**请求体:**
- JSON-RPC 2.0 格式的消息

**返回:**
- `202 Accepted` (响应通过 SSE 返回)

### GET `/sessions`
列出所有活跃会话

### DELETE `/sessions/{session_id}`
手动清理指定会话

## ⚙️ 配置

### 环境变量配置

复制 `.env.example` 为 `.env`：

```bash
cp .env.example .env
```

编辑 `.env` 文件：

```bash
# 服务器端口
PORT=8000

# 默认后端地址
DEFAULT_BACKEND_URL=http://localhost:3000

# 允许的后端列表（留空表示允许所有）
ALLOWED_BACKENDS=http://localhost:3000,http://localhost:3001

# 会话超时（秒）
SESSION_TIMEOUT=3600

# 日志级别
LOG_LEVEL=INFO
```

### 代码配置

查看和修改 `config.py`:

```python
from config import settings

print(settings.port)  # 8000
print(settings.default_backend_url)  # http://localhost:3000
```

## 🔌 在 Cursor/Claude Desktop 中使用

### 方式 1: 作为 MCP Server（推荐）

在 Cursor 的 MCP 配置中添加:

```json
{
  "mcpServers": {
    "proxy-filesystem": {
      "url": "http://localhost:8000/sse?backend=http://localhost:3000",
      "transport": "sse"
    }
  }
}
```

### 方式 2: 链式代理

```json
{
  "mcpServers": {
    "local-proxy": {
      "url": "http://localhost:8000/sse?backend=http://remote-server:3000",
      "transport": "sse"
    }
  }
}
```

## 🔧 高级用法

### 1. 连接到远程 MCP Server

```bash
# 代理远程服务器
curl -N "http://localhost:8000/sse?backend=https://mcp.example.com:3000"
```

### 2. 多后端支持

每个客户端可以连接到不同的后端：

```bash
# 客户端 A 连接到后端 1
curl -N "http://localhost:8000/sse?backend=http://backend1:3000"

# 客户端 B 连接到后端 2
curl -N "http://localhost:8000/sse?backend=http://backend2:3001"
```

### 3. 会话复用

保存 `session_id` 并在后续请求中使用：

```bash
# 首次连接
curl -N "http://localhost:8000/sse?backend=http://localhost:3000"
# 获取: session_id=abc-123

# 复用会话
curl -N "http://localhost:8000/sse?backend=http://localhost:3000&session_id=abc-123"
```

### 4. 添加认证中间件

编辑 `src/proxy.py`，添加：

```python
from fastapi import Header, HTTPException

async def verify_token(authorization: str = Header(None)):
    if not authorization or authorization != "Bearer your-secret":
        raise HTTPException(status_code=401, detail="Unauthorized")

# 在端点上添加依赖
@app.get("/sse", dependencies=[Depends(verify_token)])
async def sse_endpoint(...):
    ...
```

## 🐛 调试

### 查看日志

```bash
# 启动时增加日志详细程度
LOG_LEVEL=DEBUG uvicorn mcp_proxy:app --host 0.0.0.0 --port 8000
```

### 查看活跃会话

```bash
curl http://localhost:8000/sessions
```

### 手动清理会话

```bash
curl -X DELETE http://localhost:8000/sessions/abc-123
```

## 📝 工作原理

### 消息流程

1. **客户端连接 SSE**
   ```
   GET /sse?backend=http://backend:3000
   → 创建 ProxySession
   → 启动后端 SSE 监听器
   → 返回 endpoint 事件（包含 session_id）
   ```

2. **客户端发送请求**
   ```
   POST /messages?session_id=xxx
   → 验证 JSON-RPC 格式
   → 转发到后端
   → 返回 202 Accepted
   ```

3. **后端响应**
   ```
   后端 SSE 流 → 消息队列 → 客户端 SSE 流
   ```

### 会话管理

- 每个客户端获得独立的 `ProxySession`
- 会话包含：消息队列、HTTP 客户端、后端连接
- 客户端断开时自动清理资源

## 🚧 生产环境部署

### 使用 Gunicorn + Uvicorn Workers

```bash
pip install gunicorn

gunicorn mcp_proxy:app \
  -w 4 \
  -k uvicorn.workers.UvicornWorker \
  -b 0.0.0.0:8000 \
  --access-logfile - \
  --error-logfile -
```

### Docker 部署

创建 `Dockerfile`:

```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

CMD ["uvicorn", "mcp_proxy:app", "--host", "0.0.0.0", "--port", "8000"]
```

构建和运行：

```bash
docker build -t mcp-proxy .
docker run -p 8000:8000 mcp-proxy
```

### Nginx 反向代理

```nginx
location /mcp/ {
    proxy_pass http://localhost:8000/;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
    proxy_set_header Host $host;
    proxy_buffering off;
    proxy_cache off;
}
```

## 🤝 常见问题

### Q: 端口被占用怎么办？
```bash
# 使用其他端口
uvicorn mcp_proxy:app --host 0.0.0.0 --port 8001
```

### Q: 如何限制允许的后端？
编辑 `.env`:
```bash
ALLOWED_BACKENDS=http://localhost:3000,http://trusted-server.com
```

### Q: 如何查看详细日志？
```bash
LOG_LEVEL=DEBUG uv run python -m src.proxy
```

### Q: 支持多少并发连接？
默认无限制，可通过配置调整：
```python
# config.py
max_sessions: int = 100
```

## 📚 相关资源

- [MCP 官方文档](https://modelcontextprotocol.io)
- [FastAPI 文档](https://fastapi.tiangolo.com)
- [SSE 规范](https://html.spec.whatwg.org/multipage/server-sent-events.html)

## 📄 许可证

MIT License
