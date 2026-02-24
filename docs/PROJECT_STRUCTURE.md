# 项目结构说明

## 目录结构

```
mcp-proxy/
├── README.md                       # 项目主文档
├── LICENSE                         # MIT 许可证
├── CHANGELOG.md                    # 更新日志
├── CONTRIBUTING.md                 # 贡献指南
├── requirements.txt                # Python 依赖
├── setup.py                        # 安装配置
├── .gitignore                      # Git 忽略文件
├── .dockerignore                   # Docker 忽略文件
├── Dockerfile                      # 代理服务器镜像
├── Dockerfile.connector            # 连接器镜像
├── docker-compose.yml              # Docker Compose 配置
│
├── src/                            # 源代码目录
│   ├── __init__.py                # 包初始化
│   ├── __main__.py                # 模块入口
│   ├── proxy.py                   # 代理服务器主程序
│   ├── connector.py               # 反向连接器主程序
│   ├── reverse_connector.py       # 连接器管理模块
│   └── config.py                  # 配置管理
│
├── config/                         # 配置文件目录
│   ├── .env.example               # 环境变量示例
│   └── connector_config.yaml.example  # 连接器配置示例
│
├── examples/                       # 示例目录
│   └── simple_mcp_server.py       # 简单的 MCP Server 示例
│
├── tests/                          # 测试目录
│   ├── test_client.py             # 客户端测试
│   ├── test_reverse_simple.py     # 简单反向连接测试
│   ├── test_reverse_tools.py      # 工具列表测试
│   ├── test_reverse_connector.sh  # 连接器测试脚本
│   ├── test_reverse_complete.sh   # 完整测试脚本
│   └── test_tools_list.sh         # 工具列表测试脚本
│
├── scripts/                        # 工具脚本目录
│   ├── start_proxy.sh             # 启动代理服务器
│   ├── start_connector.sh         # 启动连接器
│   ├── quick_test.sh              # 快速测试
│   └── quick_verify.sh            # 快速验证
│
└── docs/                           # 文档目录
    ├── CONNECTOR_README.md        # 连接器详细文档
    ├── DEPLOYMENT.md              # 部署指南
    ├── ARCHITECTURE.md            # 架构设计文档
    ├── CONFIG_GUIDE.md            # 配置指南
    ├── REVERSE_QUICKSTART.md      # 反向连接快速开始
    └── PROJECT_STRUCTURE.md       # 本文档
```

## 核心模块说明

### src/proxy.py

代理服务器主程序，提供以下功能：

- **SSE 端点**：`/sse` - 客户端连接入口
- **消息端点**：`/messages` - JSON-RPC 消息发送
- **WebSocket 端点**：`/ws/connector` - 连接器注册
- **监控端点**：
  - `/health` - 健康检查
  - `/connectors` - 连接器列表
  - `/sessions` - 会话列表
  - `/stats` - 详细统计

**主要类**：
- `ProxySession` - 直连会话管理
- `ReverseProxySession` - 反向连接会话管理

### src/connector.py

反向连接器主程序，功能包括：

- 连接到代理服务器的 WebSocket
- 管理本地 MCP Server 连接
- 双向消息转发
- 自动重连和心跳
- 会话管理

**主要类**：
- `MCPConnector` - 连接器主类

### src/reverse_connector.py

连接器管理模块，用于代理服务器端：

- 管理所有反向连接器
- 维护连接器状态
- 消息队列管理
- 会话映射

**主要类**：
- `ReverseConnector` - 单个连接器的抽象
- `ReverseConnectorManager` - 全局连接器管理器

### src/config.py

配置管理模块，使用 Pydantic Settings：

- 从环境变量读取配置
- 配置验证和类型检查
- 默认值管理

**主要配置**：
- 服务器配置（HOST, PORT）
- 后端配置（DEFAULT_BACKEND_URL, ALLOWED_BACKENDS）
- 反向连接配置（ENABLE_REVERSE_CONNECTOR, CONNECTOR_TOKENS）
- 会话配置（SESSION_TIMEOUT, MAX_SESSIONS）
- 日志配置（LOG_LEVEL, LOG_FORMAT）

## 配置文件说明

### .env

代理服务器环境变量配置：

```bash
HOST=0.0.0.0
PORT=10086
DEFAULT_BACKEND_URL=http://127.0.0.1:9012
ENABLE_REVERSE_CONNECTOR=true
CONNECTOR_TOKENS=token1,token2
```

### connector_config.yaml

连接器配置文件：

```yaml
proxy_url: ws://proxy-server:10086/ws/connector
backend_id: my-server-1
token: secret-token
local_mcp_url: http://127.0.0.1:9012
```

## 运行模式

### 1. 直接运行

```bash
# 代理服务器
uv run python -m src.proxy

# 连接器
uv run python -m src.connector --config config/connector_config.yaml
```

### 2. 使用脚本

```bash
# 代理服务器
bash scripts/start_proxy.sh

# 连接器
bash scripts/start_connector.sh
```

### 3. Docker

```bash
# 使用 Docker Compose
docker-compose up -d

# 或单独运行
docker build -t mcp-proxy .
docker run -d -p 10086:10086 mcp-proxy
```

### 4. 作为模块安装

```bash
pip install -e .
mcp-proxy        # 启动代理
mcp-connector    # 启动连接器
```

## 开发指南

### 添加新功能

1. 在 `src/` 中添加代码
2. 在 `tests/` 中添加测试
3. 更新相关文档
4. 运行测试确保通过

### 代码风格

- 使用类型提示
- 添加文档字符串
- 遵循 PEP 8
- 使用 async/await

### 测试

```bash
# 运行所有测试
bash tests/test_reverse_connector.sh

# 运行特定测试
uv run python tests/test_reverse_tools.py
```

## 部署架构

### 开发环境

```
[本地] 代理 + 连接器 + MCP Server 都在同一机器
```

### 生产环境

```
[公网服务器] 代理服务器 (Nginx + SSL)
         ↓
[内网服务器] 连接器 + MCP Server
```

## 扩展性

### 添加新的监控端点

在 `src/proxy.py` 中添加：

```python
@app.get("/custom-endpoint")
async def custom_endpoint():
    return {"data": "your data"}
```

### 添加新的消息类型

在 `src/reverse_connector.py` 中扩展消息处理：

```python
if msg_type == "custom_type":
    await self.handle_custom_message(message)
```

### 添加新的配置项

在 `src/config.py` 中添加：

```python
class Settings(BaseSettings):
    custom_option: str = "default"
```

## 故障排查

### 日志位置

- 开发环境：终端输出
- Docker：`docker logs <container_name>`
- Systemd：`journalctl -u mcp-proxy`

### 常见问题

参见 [DEPLOYMENT.md](DEPLOYMENT.md) 的故障排查部分。

## 性能优化

### 代理服务器

- 调整 `MAX_SESSIONS` 限制并发会话
- 调整 `SESSION_TIMEOUT` 清理空闲会话
- 使用 Nginx 作为反向代理和负载均衡

### 连接器

- 调整重连间隔
- 优化心跳频率
- 使用连接池

## 安全建议

1. **生产环境必须启用 HTTPS/WSS**
2. **设置强密码 Token**
3. **配置后端白名单**
4. **使用防火墙限制访问**
5. **定期更新依赖**
6. **监控日志异常**

更多安全配置见 [DEPLOYMENT.md](DEPLOYMENT.md)。
