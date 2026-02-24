# MCP Proxy - 中文文档

<div align="center">

**一个强大的 MCP (Model Context Protocol) 代理服务器**

支持直连和反向连接两种模式，轻松穿透内网

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)

[English](README.md) | 中文文档

</div>

---

## ⚡ 快速开始

### 安装

```bash
git clone https://github.com/hyx-cn/mcp-proxy.git
cd mcp-proxy
pip install -r requirements.txt
```

### 启动代理服务器

```bash
# 复制配置
cp config/.env.example .env

# 启动服务
bash scripts/start_proxy.sh
```

### 在 Cursor 中配置

```json
{
  "mcpServers": {
    "my-server": {
      "url": "http://localhost:10086/sse",
      "transport": "sse"
    }
  }
}
```

## 🌟 核心特性

### 1. 直连模式

适合后端 MCP Server 可直接访问的场景

```
Cursor → MCP Proxy → MCP Server
```

### 2. 反向连接模式 ⭐

适合内网 MCP Server 需要被外网访问的场景

```
Cursor → [公网] MCP Proxy ← [内网] Connector ← MCP Server
```

**优势**：
- ✅ 无需公网 IP
- ✅ 无需端口转发
- ✅ 防火墙友好
- ✅ 多服务器接入

## 📊 架构图

### 反向连接拓扑

```mermaid
graph TB
    Client[Cursor/AI客户端<br/>任意位置]
    Proxy[MCP Proxy<br/>公网服务器<br/>proxy.example.com:10086]
    Connector1[Connector<br/>办公室内网]
    Connector2[Connector<br/>家庭内网]
    MCP1[MCP Server 1<br/>127.0.0.1:9012]
    MCP2[MCP Server 2<br/>127.0.0.1:9012]
    
    Client -->|"HTTPS/SSE<br/>backend_id=office"| Proxy
    Connector1 -->|"WSS 主动连接<br/>Token认证"| Proxy
    Connector2 -->|"WSS 主动连接<br/>Token认证"| Proxy
    Connector1 <-->|"本地HTTP"| MCP1
    Connector2 <-->|"本地HTTP"| MCP2
    
    style Client fill:#e3f2fd
    style Proxy fill:#fff3e0
    style Connector1 fill:#f3e5f5
    style Connector2 fill:#f3e5f5
    style MCP1 fill:#e8f5e9
    style MCP2 fill:#e8f5e9
```

### 消息流程

```mermaid
sequenceDiagram
    participant C as 客户端
    participant P as 代理
    participant Conn as 连接器
    participant M as MCP Server
    
    Note over Conn,M: 初始化
    Conn->>P: WebSocket连接
    Conn->>P: 注册(backend_id+token)
    P-->>Conn: 注册成功
    
    Note over C,M: 请求处理
    C->>P: GET /sse?backend_id=xxx
    P-->>C: SSE Stream
    
    C->>P: POST /messages (tools/list)
    P->>Conn: WebSocket转发
    Conn->>M: HTTP请求
    M-->>Conn: SSE响应
    Conn-->>P: WebSocket转发
    P-->>C: SSE推送结果
```

## 🔧 使用方式

### 方式一：直连模式

```bash
# 1. 启动 MCP Server
uv run python examples/simple_mcp_server.py

# 2. 启动代理
bash scripts/start_proxy.sh

# 3. 配置 Cursor
# "url": "http://localhost:10086/sse"
```

### 方式二：反向连接模式

```bash
# 1. 公网服务器启动代理
bash scripts/start_proxy.sh

# 2. 内网机器配置连接器
cp config/connector_config.yaml.example config/connector_config.yaml
vim config/connector_config.yaml

# 3. 内网机器启动连接器
bash scripts/start_connector.sh

# 4. 配置 Cursor
# "url": "http://proxy-server:10086/sse?backend_id=my-server"
```

## 🎯 使用场景

### 场景 1: 多环境切换

```json
{
  "mcpServers": {
    "dev": {"url": "http://proxy.com:10086/sse?backend_id=dev"},
    "staging": {"url": "http://proxy.com:10086/sse?backend_id=staging"},
    "prod": {"url": "http://proxy.com:10086/sse?backend_id=prod"}
  }
}
```

### 场景 2: 内网穿透

```
办公室电脑（内网）
  └─ MCP Server + Connector
       └─ 连接到公网代理

家里 / 咖啡厅（任意位置）
  └─ Cursor
       └─ 访问公网代理
            └─ 使用办公室的 MCP Server
```

### 场景 3: 统一入口

```
          MCP Proxy（统一入口）
         /     |      \
    GitHub  FileSystem  Database
     MCP      MCP        MCP
```

## 📚 文档

- [反向连接器](docs/CONNECTOR_README.md) - 详细配置指南
- [部署指南](docs/DEPLOYMENT.md) - 生产环境部署
- [架构设计](docs/ARCHITECTURE.md) - 技术架构
- [配置说明](docs/CONFIG_GUIDE.md) - 所有配置项
- [项目结构](docs/PROJECT_STRUCTURE.md) - 代码结构

## 🚢 部署

### Docker 部署

```bash
# 使用 Docker Compose
docker-compose up -d

# 或单独部署
docker build -t mcp-proxy .
docker run -d -p 10086:10086 mcp-proxy
```

### Systemd 部署

```bash
# 安装
sudo cp -r . /opt/mcp-proxy
cd /opt/mcp-proxy
pip install -r requirements.txt

# 配置服务
sudo cp examples/systemd/*.service /etc/systemd/system/
sudo systemctl enable --now mcp-proxy
```

详见 [部署指南](docs/DEPLOYMENT.md)。

## 🔐 安全配置

### 1. Token 认证

```bash
# .env
CONNECTOR_TOKENS=secure-token-1,secure-token-2
```

### 2. 后端白名单

```bash
ALLOWED_BACKENDS=http://127.0.0.1:9012,http://trusted-server:3000
```

### 3. HTTPS/WSS

使用 Nginx + Let's Encrypt：

```nginx
server {
    listen 443 ssl;
    server_name proxy.example.com;
    
    ssl_certificate /path/to/cert.pem;
    ssl_certificate_key /path/to/key.pem;
    
    location / {
        proxy_pass http://127.0.0.1:10086;
    }
}
```

## 📊 监控

### API 端点

```bash
# 健康检查
curl http://localhost:10086/health

# 连接器列表
curl http://localhost:10086/connectors

# 会话列表
curl http://localhost:10086/sessions

# 详细统计
curl http://localhost:10086/stats
```

## 🛠️ 开发

### 项目结构

```
mcp-proxy/
├── src/              # 源代码
├── config/           # 配置文件
├── docs/             # 文档
├── examples/         # 示例
├── tests/            # 测试
└── scripts/          # 工具脚本
```

### 运行测试

```bash
# 完整测试
bash tests/test_reverse_connector.sh

# Python 测试
uv run python tests/test_reverse_tools.py
```

## 🤝 贡献

欢迎贡献代码！请查看 [贡献指南](CONTRIBUTING.md)。

## 📄 许可证

MIT License - 详见 [LICENSE](LICENSE)

## 🙏 致谢

- [FastAPI](https://fastapi.tiangolo.com/)
- [MCP SDK](https://github.com/modelcontextprotocol/python-sdk)
- [websockets](https://websockets.readthedocs.io/)

---

<div align="center">

**如果这个项目对你有帮助，请给它一个 ⭐️**

Made with ❤️ by MCP Proxy Contributors

</div>
