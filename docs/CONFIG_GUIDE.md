# MCP Proxy 配置文件使用指南

## ✅ 配置文件已完全集成

系统现在完全支持通过 `.env` 文件进行配置管理！

## 📝 配置文件说明

### 配置文件位置

- **`.env`** - 实际使用的配置文件
- **`.env.example`** - 配置模板（供参考）

### 当前配置 (.env)

```bash
# 服务器配置
HOST=0.0.0.0              # 监听地址
PORT=10086                # 监听端口

# 后端服务器配置  
DEFAULT_BACKEND_URL=http://127.0.0.1:9012/sse  # 默认后端地址

# 会话配置
SESSION_TIMEOUT=3600      # 会话超时时间（秒）
MAX_SESSIONS=100          # 最大会话数
CLEANUP_INTERVAL=300      # 清理间隔（秒）

# 网络配置
BACKEND_TIMEOUT=30        # 后端连接超时（秒）
HEARTBEAT_INTERVAL=30     # SSE 心跳间隔（秒）

# 日志配置
LOG_LEVEL=INFO           # 日志级别: DEBUG, INFO, WARNING, ERROR

# 安全配置
REQUIRE_AUTH=false       # 是否需要认证
ENABLE_CORS=true        # 是否启用 CORS

# 后端白名单（可选，注释表示允许所有）
# ALLOWED_BACKENDS=http://127.0.0.1:9012,http://localhost:3000

# CORS 来源白名单（可选，注释表示允许所有）
# CORS_ORIGINS=http://localhost:3000,http://localhost:8080
```

## 🚀 启动方式

### 方式 1: 使用配置文件启动（推荐）

```bash
# 自动读取 .env 配置
uv run python -m src.proxy
```

**输出示例:**
```
============================================================
🚀 启动 MCP Proxy Server
============================================================
📡 监听地址: 0.0.0.0:10086
🎯 默认后端: http://127.0.0.1:9012/sse
📝 日志级别: INFO
⏱️  会话超时: 3600s
🔒 最大会话: 100
⚠️  允许后端: 全部（生产环境建议限制）
============================================================
```

### 方式 2: 命令行覆盖配置

```bash
# 覆盖端口
uv run python -m src.proxy 8000

# 覆盖端口和主机
uv run python -m src.proxy 8000 127.0.0.1
```

### 方式 3: 环境变量覆盖

```bash
# 环境变量优先级最高
PORT=9999 LOG_LEVEL=DEBUG uv run python -m src.proxy
```

## ⚙️ 配置项详解

### 服务器配置

| 配置项 | 类型 | 默认值 | 说明 |
|--------|------|--------|------|
| `HOST` | string | 0.0.0.0 | 监听地址，0.0.0.0 表示所有接口 |
| `PORT` | integer | 10086 | 监听端口 |

### 后端配置

| 配置项 | 类型 | 默认值 | 说明 |
|--------|------|--------|------|
| `DEFAULT_BACKEND_URL` | string | http://127.0.0.1:9012 | 默认后端 MCP Server 地址 |
| `ALLOWED_BACKENDS` | list | [] | 允许的后端白名单，空表示允许所有 |

**ALLOWED_BACKENDS 示例:**
```bash
# 单个后端
ALLOWED_BACKENDS=http://127.0.0.1:9012

# 多个后端（逗号分隔）
ALLOWED_BACKENDS=http://127.0.0.1:9012,http://localhost:3000,https://remote.example.com
```

### 会话配置

| 配置项 | 类型 | 默认值 | 说明 |
|--------|------|--------|------|
| `SESSION_TIMEOUT` | integer | 3600 | 会话超时时间（秒） |
| `MAX_SESSIONS` | integer | 100 | 最大并发会话数 |
| `CLEANUP_INTERVAL` | integer | 300 | 自动清理间隔（秒） |

### 网络配置

| 配置项 | 类型 | 默认值 | 说明 |
|--------|------|--------|------|
| `BACKEND_TIMEOUT` | integer | 30 | 后端连接超时（秒） |
| `HEARTBEAT_INTERVAL` | integer | 30 | SSE 心跳间隔（秒） |

### 日志配置

| 配置项 | 类型 | 默认值 | 说明 |
|--------|------|--------|------|
| `LOG_LEVEL` | string | INFO | 日志级别: DEBUG, INFO, WARNING, ERROR, CRITICAL |

### 安全配置

| 配置项 | 类型 | 默认值 | 说明 |
|--------|------|--------|------|
| `REQUIRE_AUTH` | boolean | false | 是否需要认证（未实现） |
| `API_KEY` | string | null | API 密钥（未实现） |
| `ENABLE_CORS` | boolean | true | 是否启用 CORS |
| `CORS_ORIGINS` | list | ["*"] | CORS 允许的来源 |

## 📋 配置优先级

配置读取优先级（从高到低）：

1. **命令行参数** - `python -m src.proxy 8000`
2. **环境变量** - `PORT=8000 python -m src.proxy`
3. **.env 文件** - `PORT=8000` in .env
4. **默认值** - config.py 中定义的默认值

## 🔧 配置最佳实践

### 开发环境

```bash
HOST=127.0.0.1
PORT=9901
LOG_LEVEL=DEBUG
# ALLOWED_BACKENDS=  # 不限制，方便开发
```

### 生产环境

```bash
HOST=0.0.0.0
PORT=10086
LOG_LEVEL=WARNING
SESSION_TIMEOUT=1800
MAX_SESSIONS=500

# 启用后端白名单（安全）
ALLOWED_BACKENDS=http://backend1:9012,http://backend2:9013

# 限制 CORS 来源
CORS_ORIGINS=https://app.example.com,https://admin.example.com
```

### 测试环境

```bash
HOST=127.0.0.1
PORT=8000
LOG_LEVEL=DEBUG
SESSION_TIMEOUT=300  # 更短的超时，方便测试
```

## 🐛 配置问题排查

### 问题 1: 配置不生效

**检查步骤:**
```bash
# 1. 确认 .env 文件存在
ls -la .env

# 2. 查看配置是否正确加载（查看启动日志）
uv run python -m src.proxy

# 3. 测试配置解析
uv run python -m src.config
```

### 问题 2: 列表字段解析错误

**错误:** `error parsing value for field "allowed_backends"`

**解决方案:**
- 不要在 .env 中设置空值，而是注释掉
- 多个值用逗号分隔，不要有空格

```bash
# ❌ 错误
ALLOWED_BACKENDS=

# ✅ 正确 - 注释掉表示使用默认值（空列表）
# ALLOWED_BACKENDS=

# ✅ 正确 - 多个值
ALLOWED_BACKENDS=http://backend1:9012,http://backend2:9013
```

### 问题 3: 端口被占用

```bash
# 检查端口占用
lsof -i :10086

# 修改 .env 中的端口
PORT=10087
```

## 📊 查看当前配置

### 方式 1: 启动时查看

服务器启动时会显示所有配置：

```bash
uv run python -m src.proxy
```

### 方式 2: 运行 config.py

```bash
uv run python -m src.config
```

输出当前所有配置项的值。

### 方式 3: 通过 API 查看

```bash
curl http://127.0.0.1:10086/
```

## 🔄 修改配置

### 热重载（开发模式）

```bash
# 使用 --reload 参数，修改代码后自动重启
uvicorn mcp_proxy:app --reload --port 10086
```

**注意:** 修改 .env 文件不会触发热重载，需要手动重启。

### 生产环境

修改 .env 后需要重启服务：

```bash
# 停止服务（Ctrl+C 或 kill）
# 重新启动
uv run python -m src.proxy
```

## 💡 高级用法

### 多环境配置

```bash
# .env.development
PORT=9901
LOG_LEVEL=DEBUG

# .env.production
PORT=10086
LOG_LEVEL=WARNING
```

使用时：
```bash
# 开发环境
cp .env.development .env
uv run python -m src.proxy

# 生产环境
cp .env.production .env
uv run python -m src.proxy
```

### Docker 环境变量

在 Docker 中使用环境变量覆盖：

```dockerfile
ENV PORT=10086
ENV DEFAULT_BACKEND_URL=http://backend:9012
ENV LOG_LEVEL=INFO
```

或使用 docker-compose:

```yaml
environment:
  - PORT=10086
  - DEFAULT_BACKEND_URL=http://backend:9012
  - LOG_LEVEL=INFO
```

## ✅ 配置完成

现在你可以：

1. ✅ 通过 `.env` 文件管理所有配置
2. ✅ 直接运行 `uv run python -m src.proxy` 启动
3. ✅ 环境变量和命令行参数可以覆盖配置
4. ✅ 查看启动日志确认配置正确加载

---

**相关文档:**
- [ARCHITECTURE.md](ARCHITECTURE.md) - 架构设计
- [CONNECTOR_README.md](CONNECTOR_README.md) - 连接器文档
- [REVERSE_QUICKSTART.md](REVERSE_QUICKSTART.md) - 反向连接快速开始
