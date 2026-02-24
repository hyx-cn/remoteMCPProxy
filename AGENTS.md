# AGENTS.md - AI Agent 协作指南

本文档为 AI Agents（如 Cursor、GitHub Copilot、Claude 等）提供项目上下文，帮助它们更好地理解和协助开发本项目。

---

## 📋 项目概述

**项目名称**: MCP Proxy  
**版本**: 1.0.0  
**语言**: Python 3.10+  
**主要框架**: FastAPI, MCP SDK, WebSockets  
**许可证**: MIT

### 核心功能

这是一个 **MCP (Model Context Protocol) 代理服务器**，支持两种工作模式：

1. **直连模式 (Direct Mode)**: 代理转发客户端请求到可直接访问的 MCP Server
2. **反向连接模式 (Reverse Connection Mode)**: 通过 WebSocket 反向连接，实现内网 MCP Server 的外网访问

### 技术栈

- **Web 框架**: FastAPI (异步 ASGI)
- **SSE 支持**: sse-starlette (Server-Sent Events)
- **WebSocket**: websockets 库
- **HTTP 客户端**: httpx (异步)
- **协议**: MCP SDK (JSON-RPC over SSE)
- **配置管理**: Pydantic Settings
- **日志**: Python logging

---

## 🏗️ 架构设计

### 整体架构

```
[客户端] ←→ [代理服务器] ←→ [后端 MCP Server]
   SSE         HTTP/WS           SSE/HTTP

直连模式:
Client → Proxy (HTTP) → MCP Server

反向连接模式:
Client → Proxy (HTTP) ← Connector (WebSocket) ← MCP Server
```

### 核心组件

#### 1. `src/proxy.py` - 代理服务器 (712 行)

**主要类**:
- `ProxySession`: 管理直连模式的客户端会话
  - 持有 `backend_url`
  - 管理后端 SSE 连接 (`backend_sse_task`)
  - 维护消息队列 (`message_queue`)
  - 提取并存储后端 `session_id`
  
- `ReverseProxySession`: 管理反向连接模式的客户端会话
  - 关联到 `ReverseConnector` 实例
  - 转发消息到 WebSocket 连接器
  - 从消息队列读取响应

**关键端点**:
- `GET /sse`: SSE 流连接入口
  - `?backend=<url>`: 指定直连后端
  - `?backend_id=<id>`: 指定反向连接后端
- `POST /messages`: JSON-RPC 消息发送
- `WebSocket /ws/connector`: 连接器注册端点
- `GET /health`: 健康检查
- `GET /connectors`: 连接器列表
- `GET /sessions`: 会话列表
- `GET /stats`: 详细统计

**工作流程**:
1. 客户端 `GET /sse` 建立 SSE 连接
2. 根据参数选择模式：
   - 有 `backend_id` → 使用 `ReverseProxySession`
   - 有 `backend` 或使用默认 → 使用 `ProxySession`
3. 客户端 `POST /messages` 发送 JSON-RPC 请求
4. 代理转发到后端（直接 HTTP 或通过 WebSocket）
5. 后端响应通过 SSE 流推送给客户端

#### 2. `src/connector.py` - 反向连接器 (421 行)

**主要类**:
- `MCPConnector`: 反向连接器主类
  - 连接到代理的 WebSocket (`proxy_url`)
  - 连接到本地 MCP Server (`local_mcp_url`)
  - 管理会话映射 (`session_mapping`: proxy_session_id → local_session_id)
  - 维护 SSE 监听任务 (`sse_tasks`)

**核心方法**:
- `connect_to_proxy()`: 建立 WebSocket 连接
- `register()`: 向代理注册（发送 backend_id 和 token）
- `listen_to_proxy()`: 监听代理发来的请求
- `forward_to_local_mcp()`: 转发请求到本地 MCP Server
- `listen_to_local_mcp_session()`: 为每个会话创建独立的 SSE 连接
- `heartbeat()`: 定期发送心跳保持连接
- `run()`: 主循环，包含自动重连逻辑

**SSE 处理机制**:
- 每个客户端会话创建一个独立的本地 SSE 连接
- 从 SSE 流中提取 `local_session_id`
- 将所有 SSE 事件通过 WebSocket 转发给代理
- 支持并发处理多个客户端会话

#### 3. `src/reverse_connector.py` - 连接器管理 (196 行)

**主要类**:
- `ReverseConnector`: 单个反向连接器的抽象
  - 持有 WebSocket 连接
  - 管理消息队列
  - 维护会话映射
  - 跟踪连接状态和活动时间

- `ReverseConnectorManager`: 全局连接器管理器（单例）
  - 注册/注销连接器
  - 查找连接器
  - 获取统计信息

**线程安全**:
- 使用 `asyncio.Lock` 保护共享数据
- 所有操作都是异步的

#### 4. `src/config.py` - 配置管理 (174 行)

使用 Pydantic Settings 管理配置，支持环境变量和默认值。

**主要配置项**:
- 服务器配置: `HOST`, `PORT`
- 后端配置: `DEFAULT_BACKEND_URL`, `ALLOWED_BACKENDS`
- 反向连接: `ENABLE_REVERSE_CONNECTOR`, `CONNECTOR_TOKENS`
- 会话管理: `SESSION_TIMEOUT`, `MAX_SESSIONS`
- 日志: `LOG_LEVEL`, `LOG_FORMAT`

---

## 💻 代码约定和风格

### Python 风格

1. **类型提示**: 所有函数使用类型提示
   ```python
   async def process_message(message: Dict[str, Any]) -> Optional[JSONRPCMessage]:
   ```

2. **异步优先**: 所有 I/O 操作使用 `async/await`
   ```python
   async with httpx.AsyncClient() as client:
       response = await client.get(url)
   ```

3. **文档字符串**: 使用三引号文档字符串
   ```python
   """
   函数简短描述
   
   Args:
       param1: 参数1说明
       param2: 参数2说明
       
   Returns:
       返回值说明
   """
   ```

4. **日志规范**:
   - DEBUG: 详细调试信息
   - INFO: 正常操作信息（启动、连接、请求）
   - WARNING: 警告信息（重试、超时）
   - ERROR: 错误信息（异常、失败）
   
   ```python
   logger.info(f"[{session_id}] 启动 SSE 连接")
   logger.error(f"[{session_id}] 连接失败: {e}")
   ```

5. **异常处理**: 始终捕获并记录异常
   ```python
   try:
       await operation()
   except Exception as e:
       logger.error(f"操作失败: {e}")
       raise
   ```

### 命名约定

- **类名**: PascalCase (`ProxySession`, `MCPConnector`)
- **函数/方法**: snake_case (`connect_to_proxy`, `listen_to_backend`)
- **常量**: UPPER_SNAKE_CASE (`DEFAULT_BACKEND_URL`, `MAX_SESSIONS`)
- **私有方法**: 下划线前缀 (`_listen_backend_sse`, `_extract_session_id`)

### 文件组织

```python
# 1. 标准库导入
import asyncio
import json
from typing import Dict, Optional

# 2. 第三方库导入
from fastapi import FastAPI
import httpx

# 3. 本地模块导入
from src.config import settings
from src.reverse_connector import ReverseConnector

# 4. 常量定义
DEFAULT_TIMEOUT = 30

# 5. 类定义
class MyClass:
    pass

# 6. 函数定义
def my_function():
    pass

# 7. 主入口
if __name__ == "__main__":
    main()
```

---

## 🔧 关键概念和机制

### 1. 会话管理

**会话 ID 层级**:
```
Client Session ID (代理分配)
    ↓
Proxy Session (ProxySession 或 ReverseProxySession)
    ↓
Backend Session ID (后端 MCP Server 分配)
```

**会话生命周期**:
1. 客户端连接 `/sse` → 创建 `session_id`
2. 创建对应的 Session 对象
3. 首次 `POST /messages` → 建立后端连接
4. 从后端 SSE 流提取 `backend_session_id`
5. 后续请求使用 `backend_session_id`
6. 超时或断开 → 清理会话

### 2. SSE 流处理

**SSE 事件格式**:
```
event: endpoint
data: session_id=abc-123

event: message
data: {"jsonrpc": "2.0", "result": {...}}
```

**处理流程**:
1. 解析 `event:` 行获取事件类型
2. 解析 `data:` 行获取数据
3. 特殊处理 `endpoint` 事件（提取 session_id）
4. 转发其他事件到客户端

### 3. WebSocket 消息协议

**注册消息** (Connector → Proxy):
```json
{
  "type": "register",
  "backend_id": "my-server-1",
  "token": "secret-token",
  "metadata": {
    "version": "1.0.0",
    "local_mcp_url": "http://127.0.0.1:9012"
  }
}
```

**请求转发** (Proxy → Connector):
```json
{
  "type": "request",
  "backend_id": "my-server-1",
  "session_id": "client-session-id",
  "data": {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "tools/list"
  }
}
```

**响应转发** (Connector → Proxy):
```json
{
  "type": "response",
  "backend_id": "my-server-1",
  "session_id": "client-session-id",
  "data": "event: message\ndata: {...}"
}
```

**心跳** (Connector → Proxy):
```json
{
  "type": "heartbeat",
  "backend_id": "my-server-1",
  "timestamp": "2026-02-15T19:00:00"
}
```

### 4. 错误处理策略

**连接器自动重连**:
- WebSocket 断开 → 等待 `reconnect_interval` 秒 → 重新连接
- 重连时保留会话映射（可能需要清理）
- 无限重试直到手动停止

**会话超时**:
- 定期检查 `last_activity`
- 超过 `SESSION_TIMEOUT` → 清理会话
- 关闭后端连接和任务

**后端错误传递**:
- 后端 HTTP 错误 → 记录日志 → 继续监听 SSE
- 后端 SSE 断开 → 等待重连或清理会话
- JSON-RPC 错误 → 透传给客户端

---

## 🛠️ 开发指南

### 添加新功能

#### 示例：添加连接器状态检查端点

1. **在 `src/proxy.py` 中添加端点**:

```python
@app.get("/connector/{backend_id}/status")
async def get_connector_status(backend_id: str):
    """获取特定连接器的详细状态"""
    connector = reverse_connector_manager.get(backend_id)
    if not connector:
        raise HTTPException(status_code=404, detail=f"Backend {backend_id} not found")
    
    return {
        "backend_id": connector.backend_id,
        "is_active": connector.is_active,
        "connected_at": connector.connected_at.isoformat(),
        "last_activity": connector.last_activity.isoformat(),
        "session_count": len(connector.session_mapping),
        "metadata": connector.metadata
    }
```

2. **更新文档**:
   - 在 `README.md` 的 API 端点表格中添加新端点
   - 在 `docs/ARCHITECTURE.md` 中说明新功能

3. **添加测试**:
```bash
# tests/test_connector_status.sh
curl http://localhost:10086/connector/my-server-1/status | jq
```

#### 示例：添加请求限流

1. **在 `src/config.py` 添加配置**:

```python
class Settings(BaseSettings):
    # ... 现有配置 ...
    rate_limit_enabled: bool = False
    rate_limit_requests: int = 100
    rate_limit_period: int = 60  # 秒
```

2. **在 `src/proxy.py` 实现限流逻辑**:

```python
from collections import defaultdict
from datetime import datetime, timedelta

# 请求计数器
request_counts = defaultdict(list)

async def check_rate_limit(client_ip: str):
    """检查请求频率限制"""
    if not settings.rate_limit_enabled:
        return True
    
    now = datetime.now()
    cutoff = now - timedelta(seconds=settings.rate_limit_period)
    
    # 清理过期记录
    request_counts[client_ip] = [
        t for t in request_counts[client_ip] if t > cutoff
    ]
    
    # 检查是否超限
    if len(request_counts[client_ip]) >= settings.rate_limit_requests:
        return False
    
    request_counts[client_ip].append(now)
    return True

@app.post("/messages")
async def messages_endpoint(request: Request, session_id: str):
    client_ip = request.client.host
    if not await check_rate_limit(client_ip):
        raise HTTPException(status_code=429, detail="Rate limit exceeded")
    # ... 现有逻辑 ...
```

### 调试技巧

#### 1. 启用详细日志

```bash
# .env
LOG_LEVEL=DEBUG
```

#### 2. 查看 SSE 流

```bash
# 直接查看 SSE 流（不会被 JSON 解析）
curl -N http://localhost:10086/sse
```

#### 3. 测试 WebSocket 连接

```python
# test_ws.py
import asyncio
import websockets
import json

async def test_ws():
    uri = "ws://localhost:10086/ws/connector"
    async with websockets.connect(uri) as ws:
        # 发送注册
        await ws.send(json.dumps({
            "type": "register",
            "backend_id": "test-1",
            "token": "test-token"
        }))
        
        # 接收响应
        response = await ws.recv()
        print(f"Response: {response}")

asyncio.run(test_ws())
```

#### 4. 模拟客户端请求

```python
# test_client_simple.py
import httpx
import asyncio

async def test_client():
    async with httpx.AsyncClient() as client:
        # 建立 SSE 连接
        async with client.stream('GET', 'http://localhost:10086/sse') as response:
            async for line in response.aiter_lines():
                print(f"SSE: {line}")
                
                # 提取 session_id 后发送请求
                if 'session_id=' in line:
                    session_id = line.split('session_id=')[1].split()[0]
                    
                    # 发送 initialize 请求
                    await client.post(
                        f'http://localhost:10086/messages?session_id={session_id}',
                        json={
                            "jsonrpc": "2.0",
                            "id": 1,
                            "method": "initialize",
                            "params": {
                                "protocolVersion": "2024-11-05",
                                "capabilities": {},
                                "clientInfo": {"name": "test", "version": "1.0"}
                            }
                        }
                    )

asyncio.run(test_client())
```

#### 5. 监控会话状态

```bash
# 实时监控
watch -n 1 'curl -s http://localhost:10086/sessions | jq'

# 查看统计
curl http://localhost:10086/stats | jq
```

### 性能优化建议

1. **连接池**: 为 httpx 客户端配置连接池
   ```python
   limits = httpx.Limits(max_keepalive_connections=20, max_connections=100)
   client = httpx.AsyncClient(limits=limits)
   ```

2. **会话清理**: 定期清理过期会话
   ```python
   async def cleanup_sessions():
       while True:
           await asyncio.sleep(60)
           cleanup_expired_sessions()
   ```

3. **消息队列大小**: 限制队列大小防止内存溢出
   ```python
   self.message_queue = asyncio.Queue(maxsize=1000)
   ```

---

## 🧪 测试

### 单元测试（建议添加）

```python
# tests/test_session.py
import pytest
from src.proxy import ProxySession

@pytest.mark.asyncio
async def test_session_creation():
    session = ProxySession("test-123", "http://localhost:9012")
    assert session.session_id == "test-123"
    assert session.backend_url == "http://localhost:9012"
    assert session.backend_session_id is None
```

### 集成测试

```bash
# 完整的端到端测试
bash tests/test_reverse_connector.sh

# 测试工具列表
bash tests/test_reverse_complete.sh

# Python 测试脚本
uv run python tests/test_reverse_tools.py
```

### 手动测试流程

1. **启动后端 MCP Server**:
   ```bash
   uv run python examples/simple_mcp_server.py
   ```

2. **启动代理服务器**:
   ```bash
   bash scripts/start_proxy.sh
   ```

3. **（可选）启动连接器**:
   ```bash
   bash scripts/start_connector.sh config/connector_config.yaml
   ```

4. **测试直连模式**:
   ```bash
   curl http://localhost:10086/sse
   ```

5. **测试反向连接模式**:
   ```bash
   curl http://localhost:10086/sse?backend_id=my-server-1
   ```

---

## 📝 常见任务

### 任务 1: 添加新的监控指标

**需要修改的文件**: `src/proxy.py`

```python
# 在 /stats 端点中添加新指标
@app.get("/stats")
async def get_stats():
    stats = {
        "direct_sessions": len([s for s in sessions.values() if isinstance(s, ProxySession)]),
        "reverse_sessions": len([s for s in sessions.values() if isinstance(s, ReverseProxySession)]),
        # 新增：平均会话持续时间
        "avg_session_duration": calculate_avg_session_duration(),
        # 新增：每分钟请求数
        "requests_per_minute": calculate_rpm(),
    }
    return stats
```

### 任务 2: 修改连接器心跳间隔

**需要修改的文件**: `config/connector_config.yaml`

```yaml
heartbeat_interval: 15  # 从 30 改为 15 秒
```

或在代码中修改默认值：`src/connector.py`

```python
self.heartbeat_interval = config.get('heartbeat_interval', 15)  # 默认 15 秒
```

### 任务 3: 添加连接器认证失败通知

**需要修改的文件**: `src/proxy.py`

在 WebSocket 端点的认证部分：

```python
@app.websocket("/ws/connector")
async def websocket_connector_endpoint(websocket: WebSocket):
    # ... 现有代码 ...
    
    if not verify_connector_token(token):
        logger.warning(f"认证失败: backend_id={backend_id}, token={token[:8]}...")
        
        # 发送失败消息
        await websocket.send_json({
            'type': 'register_failed',
            'message': 'Invalid token',
            'backend_id': backend_id
        })
        
        await websocket.close(code=1008, reason="Invalid token")
        return
```

---

## ⚠️ 注意事项和陷阱

### 1. SSE 流消费问题

**问题**: httpx 的 SSE 流只能被读取一次

**错误示例**:
```python
# ❌ 错误：尝试多次读取同一个流
async with response.aiter_lines() as lines:
    for line in lines:
        if 'session_id' in line:
            extract_session_id(line)
            break  # 这里 break 后，流已经被部分消费
    
    # 这里再次读取会失败！
    for line in lines:
        process_line(line)
```

**正确做法**:
```python
# ✅ 正确：一次性处理整个流
async with response.aiter_lines() as lines:
    session_id = None
    for line in lines:
        # 先提取 session_id
        if not session_id and 'session_id' in line:
            session_id = extract_session_id(line)
        
        # 继续处理所有行
        process_line(line)
```

或者为每个会话创建新的 SSE 连接（本项目采用的方案）。

### 2. WebSocket 连接状态检查

**问题**: `websockets` 库的连接对象没有 `.closed` 属性

**错误示例**:
```python
# ❌ 错误
if self.websocket.closed:
    await self.reconnect()
```

**正确做法**:
```python
# ✅ 正确：通过异常处理检测断开
try:
    await self.websocket.send(data)
except Exception as e:
    logger.error("WebSocket 已断开")
    await self.reconnect()
```

### 3. 会话映射管理

**问题**: 代理和连接器都需要维护会话映射

**注意**:
- 代理: `session_id` (客户端) → `ReverseConnector` → `backend_session_id`
- 连接器: `proxy_session_id` → `local_session_id`

确保在会话结束时清理两端的映射。

### 4. 配置导入路径

**问题**: 模块作为包运行和直接运行时导入路径不同

**解决方案**: 使用 try-except 处理
```python
try:
    from src.config import settings
except ImportError:
    from config import settings
```

### 5. 异步任务清理

**问题**: 后台任务可能导致资源泄漏

**正确做法**:
```python
# 在清理时取消所有任务
for task in self.sse_tasks.values():
    if not task.done():
        task.cancel()

# 等待任务完成
await asyncio.gather(*self.sse_tasks.values(), return_exceptions=True)
```

---

## 🔍 代码审查清单

当审查或修改代码时，检查以下项：

- [ ] 是否使用了类型提示？
- [ ] 是否有适当的异常处理？
- [ ] 是否记录了日志（INFO/ERROR）？
- [ ] 异步函数是否使用了 `await`？
- [ ] 是否有资源泄漏风险（未关闭的连接、未取消的任务）？
- [ ] 会话是否正确清理？
- [ ] 是否处理了超时情况？
- [ ] 错误消息是否包含足够的上下文（session_id, backend_id）？
- [ ] 是否遵循了项目的命名约定？
- [ ] 新功能是否更新了文档？

---

## 📚 相关资源

### 项目文档
- [README.md](README.md) - 项目主文档
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) - 架构设计
- [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) - 部署指南
- [docs/CONNECTOR_README.md](docs/CONNECTOR_README.md) - 连接器文档

### 外部文档
- [FastAPI 文档](https://fastapi.tiangolo.com/)
- [MCP 协议规范](https://modelcontextprotocol.io/)
- [httpx 文档](https://www.python-httpx.org/)
- [websockets 文档](https://websockets.readthedocs.io/)
- [SSE 规范](https://html.spec.whatwg.org/multipage/server-sent-events.html)

---

## 🎯 快速命令参考

```bash
# 启动服务
bash scripts/start_proxy.sh
bash scripts/start_connector.sh

# 测试
bash tests/test_reverse_connector.sh
uv run python tests/test_reverse_tools.py

# 监控
curl http://localhost:10086/health
curl http://localhost:10086/connectors | jq
curl http://localhost:10086/sessions | jq
curl http://localhost:10086/stats | jq

# 调试
LOG_LEVEL=DEBUG uv run python -m src.proxy
LOG_LEVEL=DEBUG uv run python -m src.connector --config config/connector_config.yaml

# Docker
docker-compose up -d
docker-compose logs -f
docker-compose down
```

---

## 🤝 AI Agent 协作建议

### 当修改代码时

1. **理解上下文**: 先查看相关的类和方法签名
2. **保持一致性**: 遵循现有的代码风格和命名约定
3. **添加日志**: 在关键操作处添加日志
4. **处理异常**: 所有外部调用都要有异常处理
5. **更新文档**: 如果改变了 API 或行为，更新相关文档

### 当添加新功能时

1. **检查配置**: 是否需要新的配置项？添加到 `src/config.py`
2. **考虑两种模式**: 新功能是否同时支持直连和反向连接？
3. **添加监控**: 是否需要在 `/stats` 中暴露新指标？
4. **编写测试**: 至少添加一个集成测试脚本
5. **更新 README**: 在主文档中说明新功能

### 当调试问题时

1. **查看日志**: 检查终端输出或日志文件
2. **检查会话**: 使用 `/sessions` 端点查看会话状态
3. **验证配置**: 确认 `.env` 和 `connector_config.yaml` 配置正确
4. **测试连接**: 使用 `curl` 或 Python 脚本测试端点
5. **查看文档**: 参考 `docs/` 目录中的相关文档

---