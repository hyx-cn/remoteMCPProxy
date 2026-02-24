# MCP Connector - 反向连接器使用文档

## 概述

MCP Connector 是一个反向连接器，允许内网的 MCP Server 主动连接到公网的代理服务器，从而解决内网 MCP Server 无公网 IP 的问题。

## 架构

```
[客户端 Cursor] ←→ [代理服务器 (公网)] ←→ [连接器 (内网)] ←→ [MCP Server (内网)]
```

- **代理服务器**: 部署在有公网 IP 的服务器上
- **连接器**: 部署在内网，与 MCP Server 同一网络
- **连接方式**: 连接器通过 WebSocket 主动连接代理服务器
- **认证**: 使用 Token 进行身份验证

## 快速开始

### 1. 准备工作

确保已安装依赖：

```bash
cd mcp-proxy
uv pip install websockets pyyaml --index-url https://pypi.org/simple
```

### 2. 配置连接器

创建配置文件 `connector_config.yaml`:

```yaml
# 代理服务器 WebSocket 地址
proxy_url: ws://your-proxy-server.com:10086/ws/connector

# 后端标识符（唯一）
backend_id: my-internal-server

# 认证 Token
token: your-secret-token-12345

# 本地 MCP Server 地址
local_mcp_url: http://127.0.0.1:9012

# 重连间隔（秒）
reconnect_interval: 5

# 心跳间隔（秒）
heartbeat_interval: 30
```

### 3. 启动本地 MCP Server

```bash
# 启动 FastMCP 示例服务器
uv run python examples/simple_mcp_server.py
```

### 4. 启动连接器

```bash
# 使用默认配置文件
uv run python -m src.connector --config config/connector_config.yaml
```

### 5. 客户端连接

在 Cursor 的 MCP 配置中：

```json
{
  "mcpServers": {
    "my-internal-server": {
      "url": "http://your-proxy-server.com:10086/sse?backend_id=my-internal-server",
      "transport": "sse"
    }
  }
}
```

## 配置说明

### 连接器配置（connector_config.yaml）

| 配置项 | 必需 | 说明 | 示例 |
|--------|------|------|------|
| `proxy_url` | 是 | 代理服务器 WebSocket 地址 | `ws://proxy.com:10086/ws/connector` |
| `backend_id` | 是 | 后端唯一标识符 | `my-internal-server` |
| `token` | 是 | 认证 Token | `your-secret-token-123` |
| `local_mcp_url` | 是 | 本地 MCP Server 地址 | `http://127.0.0.1:9012` |
| `reconnect_interval` | 否 | 重连间隔（秒） | `5` |
| `heartbeat_interval` | 否 | 心跳间隔（秒） | `30` |

### 代理服务器配置（.env）

在代理服务器的 `.env` 文件中添加：

```bash
# 启用反向连接
ENABLE_REVERSE_CONNECTOR=true

# 允许的 Token 列表（逗号分隔）
CONNECTOR_TOKENS=token1,token2,token3

# 连接器超时时间（秒）
CONNECTOR_TIMEOUT=300
```

**注意**: 如果不配置 `CONNECTOR_TOKENS`，则允许所有 Token（开发模式，不安全）。

## 使用场景

### 场景 1: 单个内网 MCP Server

```yaml
# 连接器 A
proxy_url: ws://proxy.example.com:10086/ws/connector
backend_id: office-server
token: token-office-123
local_mcp_url: http://127.0.0.1:9012
```

客户端配置：
```json
{
  "mcpServers": {
    "office": {
      "url": "http://proxy.example.com:10086/sse?backend_id=office-server",
      "transport": "sse"
    }
  }
}
```

### 场景 2: 多个内网 MCP Server

```yaml
# 连接器 A - 办公室
backend_id: office-server
token: token-office-123
local_mcp_url: http://127.0.0.1:9012

# 连接器 B - 家里
backend_id: home-server
token: token-home-456
local_mcp_url: http://127.0.0.1:9012
```

客户端配置：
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

## 监控和管理

### 查看连接器状态

```bash
# 查看所有反向连接器
curl http://proxy.example.com:10086/connectors

# 查看所有会话
curl http://proxy.example.com:10086/sessions

# 健康检查
curl http://proxy.example.com:10086/health

# 详细统计
curl http://proxy.example.com:10086/stats
```

### 查看连接器日志

连接器会输出详细日志：

```
2024-01-01 12:00:00 - 连接到代理服务器: ws://proxy.com:10086/ws/connector
2024-01-01 12:00:01 - ✅ WebSocket 连接成功
2024-01-01 12:00:01 - 发送注册消息: backend_id=my-server
2024-01-01 12:00:01 - ✅ 注册成功
2024-01-01 12:00:02 - 连接到本地 MCP Server: http://127.0.0.1:9012/sse
2024-01-01 12:00:02 - ✅ 连接到本地 MCP Server SSE 流成功
2024-01-01 12:00:03 - ✅ 获取本地 session_id: abc123...
```

## 部署指南

### 开发环境

1. **启动代理服务器**:
```bash
uv run python -m src.proxy
```

2. **启动本地 MCP Server**:
```bash
uv run python examples/simple_mcp_server.py
```

3. **启动连接器**:
```bash
uv run python -m src.connector --config config/connector_config.yaml
```

### 生产环境

#### 代理服务器（公网）

1. 使用 systemd 服务：

```bash
# /etc/systemd/system/mcp-proxy.service
[Unit]
Description=MCP Proxy Server
After=network.target

[Service]
Type=simple
User=mcp
WorkingDirectory=/opt/mcp-proxy
Environment="PATH=/opt/mcp-proxy/.venv/bin"
ExecStart=/opt/mcp-proxy/.venv/bin/python -m src.proxy
Restart=always

[Install]
WantedBy=multi-user.target
```

2. 启动服务：
```bash
sudo systemctl enable mcp-proxy
sudo systemctl start mcp-proxy
```

3. 使用 Nginx 反向代理（可选）：

```nginx
upstream mcp_proxy {
    server 127.0.0.1:10086;
}

server {
    listen 80;
    server_name proxy.example.com;
    
    location / {
        proxy_pass http://mcp_proxy;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

#### 连接器（内网）

1. 创建 systemd 服务：

```bash
# /etc/systemd/system/mcp-connector.service
[Unit]
Description=MCP Connector
After=network.target

[Service]
Type=simple
User=mcp
WorkingDirectory=/opt/mcp-connector
Environment="PATH=/opt/mcp-connector/.venv/bin"
ExecStart=/opt/mcp-connector/.venv/bin/python -m src.connector --config /opt/mcp-connector/config/connector_config.yaml
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

2. 启动服务：
```bash
sudo systemctl enable mcp-connector
sudo systemctl start mcp-connector
```

### Docker 部署

#### 连接器 Dockerfile（简化示例，建议参考 `docs/DEPLOYMENT.md`）

```dockerfile
FROM python:3.11-slim

WORKDIR /app

RUN pip install --no-cache-dir websockets pyyaml httpx

COPY src/ ./src/
COPY config/connector_config.yaml ./config/connector_config.yaml

CMD ["python", "-m", "src.connector", "--config", "config/connector_config.yaml"]
```

构建和运行：

```bash
docker build -t mcp-connector .
docker run -d --name mcp-connector \
  --network host \
  -v $(pwd)/config/connector_config.yaml:/app/config/connector_config.yaml \
  mcp-connector
```

## 故障排查

### 问题 1: 连接器无法连接到代理

**症状**: `❌ 连接失败: Connection refused`

**解决方案**:
1. 检查代理服务器是否运行
2. 检查防火墙是否开放端口
3. 检查 `proxy_url` 配置是否正确
4. 尝试 ping 代理服务器

### 问题 2: Token 认证失败

**症状**: `❌ 注册失败: Invalid token`

**解决方案**:
1. 检查 `.env` 中的 `CONNECTOR_TOKENS` 配置
2. 确保连接器的 `token` 在允许列表中
3. 检查 Token 是否有特殊字符需要转义

### 问题 3: 无法连接到本地 MCP Server

**症状**: `❌ 连接本地 MCP Server 失败`

**解决方案**:
1. 检查本地 MCP Server 是否运行
2. 检查 `local_mcp_url` 配置是否正确
3. 尝试直接访问: `curl http://127.0.0.1:9012/sse`

### 问题 4: 连接频繁断开重连

**解决方案**:
1. 检查网络稳定性
2. 增加 `heartbeat_interval`
3. 检查代理服务器负载
4. 查看日志确定断开原因

### 问题 5: 客户端找不到后端

**症状**: `Backend xxx not connected`

**解决方案**:
1. 确认连接器已启动并注册成功
2. 检查 `backend_id` 是否匹配
3. 访问 `/connectors` 端点查看已连接的后端

## 安全建议

1. **使用 WSS (加密 WebSocket)**:
   - 生产环境使用 `wss://` 而不是 `ws://`
   - 配置 SSL 证书

2. **Token 管理**:
   - 使用强随机 Token
   - 定期轮换 Token
   - 不要将 Token 提交到代码仓库

3. **网络隔离**:
   - 连接器只需访问代理服务器和本地 MCP Server
   - 限制代理服务器的入站连接

4. **监控告警**:
   - 监控连接器连接状态
   - 设置异常连接告警
   - 记录所有认证失败

## 性能优化

1. **连接池**: 如果有多个本地 MCP Server，考虑使用连接池

2. **消息队列**: 对于高频消息，使用适当大小的队列

3. **心跳间隔**: 根据网络情况调整心跳间隔，避免过于频繁

4. **重连策略**: 使用指数退避算法避免连接风暴

## 常见问题

**Q: 代理服务器重启后连接器会自动重连吗？**  
A: 是的，连接器有自动重连机制，默认每 5 秒尝试重连。

**Q: 一个连接器可以连接多个 MCP Server 吗？**  
A: 不可以，一个连接器只能连接一个 MCP Server。如需多个，请运行多个连接器实例。

**Q: 支持 stdio 模式的 MCP Server 吗？**  
A: 当前版本只支持 SSE 模式，stdio 支持计划中。

**Q: 如何查看连接器的版本？**  
A: 查看元数据中的版本信息，或检查代码中的 version 字段。

**Q: 连接器消耗多少资源？**  
A: 非常少，通常 < 50MB 内存，CPU 使用率 < 1%。

## 更多资源

- **主文档**: [../README.md](../README.md)
- **配置指南**: [CONFIG_GUIDE.md](CONFIG_GUIDE.md)
- **部署与反向连接**: [REVERSE_QUICKSTART.md](REVERSE_QUICKSTART.md)

## 技术支持

遇到问题？
1. 查看日志文件
2. 检查配置文件
3. 访问监控端点
4. 查阅故障排查部分
