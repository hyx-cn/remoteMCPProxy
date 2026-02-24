# 反向连接器快速入门

## 什么是反向连接器？

反向连接器解决了一个常见问题：**内网的 MCP Server 如何被外网的客户端访问？**

传统方式需要内网 MCP Server 有公网 IP 或配置端口转发。反向连接器通过让内网服务**主动连接**到公网代理服务器，实现了无需公网 IP 的远程访问。

## 架构对比

### 传统直连模式
```
客户端 → 代理服务器 → MCP Server (需要公网 IP)
```

### 反向连接模式
```
客户端 → 代理服务器 ←主动连接← 连接器 ←→ MCP Server (内网)
```

## 5 分钟快速开始

### 步骤 1: 启动后端 MCP Server

```bash
cd mcp-proxy
uv run python examples/simple_mcp_server.py
```

应该看到:
```
FastMCP 2.14.5
Starting MCP server on http://127.0.0.1:9012/sse
```

### 步骤 2: 启动代理服务器

```bash
# 新终端
cd mcp-proxy
bash scripts/start_proxy.sh
```

应该看到:
```
🚀 MCP Proxy Server 启动成功
📡 监听地址: 0.0.0.0:10086
```

### 步骤 3: 启动连接器

```bash
# 新终端
cd mcp-proxy
uv run python -m src.connector --config config/connector_config.yaml
```

应该看到:
```
🚀 MCP Connector 启动
Backend ID: test-server-1
✅ WebSocket 连接成功
✅ 注册成功
✅ 连接到本地 MCP Server SSE 流成功
```

### 步骤 4: 测试连接

```bash
# 查看已连接的后端
curl http://127.0.0.1:10086/connectors

# 应该看到 test-server-1
```

### 步骤 5: 通过 backend_id 连接

```bash
# 终端 1: 连接 SSE
curl -N "http://127.0.0.1:10086/sse?backend_id=test-server-1"

# 你会看到:
# event: endpoint
# data: /messages?session_id=xxxxx

# 终端 2: 发送请求（使用上面的 session_id）
curl -X POST "http://127.0.0.1:10086/messages?session_id=xxxxx" \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'

# 在终端 1 会看到工具列表响应
```

### 步骤 6: 运行自动化测试

```bash
bash tests/test_reverse_connector.sh
```

## 关键概念

### backend_id
用于标识特定的反向连接后端，客户端通过 backend_id 指定要连接哪个内网服务。

**示例**:
- `backend_id=office-server` - 办公室的 MCP Server
- `backend_id=home-server` - 家里的 MCP Server

### Token 认证
连接器连接到代理服务器时需要提供 Token 进行认证。

**配置示例**:
```yaml
# connector_config.yaml
token: my-secret-token-12345
```

```bash
# .env (代理服务器)
CONNECTOR_TOKENS=my-secret-token-12345,another-token
```

### 两种连接模式

**直连模式** (原有功能):
```bash
curl -N "http://127.0.0.1:10086/sse?backend=http://some-server:3000"
```

**反向连接模式** (新功能):
```bash
curl -N "http://127.0.0.1:10086/sse?backend_id=test-server-1"
```

## 在 Cursor 中使用

### 配置文件

编辑 Cursor 的 MCP 配置:

```json
{
  "mcpServers": {
    "internal-server": {
      "url": "http://127.0.0.1:10086/sse?backend_id=test-server-1",
      "transport": "sse"
    }
  }
}
```

### 多个内网服务器

```json
{
  "mcpServers": {
    "office": {
      "url": "http://proxy.example.com:10086/sse?backend_id=office-server",
      "transport": "sse"
    },
    "home": {
      "url": "http://proxy.example.com:10086/sse?backend_id=home-server",
      "transport": "sse"
    }
  }
}
```

## 监控命令

```bash
# 查看所有反向连接器
curl http://127.0.0.1:10086/connectors

# 查看所有会话（包括直连和反向连接）
curl http://127.0.0.1:10086/sessions

# 健康检查
curl http://127.0.0.1:10086/health

# 详细统计
curl http://127.0.0.1:10086/stats
```

## 常见问题

**Q: 连接器断开后会自动重连吗？**  
A: 是的，连接器有自动重连机制。

**Q: 可以同时使用直连和反向连接吗？**  
A: 可以！两种模式完全兼容。

**Q: Token 需要配置吗？**  
A: 开发模式不配置也可以（不安全）。生产环境强烈建议配置。

**Q: 如何知道连接器是否在线？**  
A: 访问 `/connectors` 端点查看。

## 下一步

- **部署指南**: 查看 [CONNECTOR_README.md](CONNECTOR_README.md)
- **配置详解**: 查看 [CONFIG_GUIDE.md](CONFIG_GUIDE.md)
- **主文档**: 查看 [../README.md](../README.md)

## 技术细节

### 消息流向

```
客户端请求 → 代理 POST /messages → WebSocket → 连接器 → 本地 MCP POST
                ↓
客户端 SSE ← 代理 SSE 队列 ← WebSocket ← 连接器 ← 本地 MCP SSE
```

### 会话映射

- 客户端 session_id: 代理生成
- 后端 session_id: 本地 MCP Server 生成
- 代理负责映射两者关系

现在你拥有一个完整的反向连接系统！🚀
