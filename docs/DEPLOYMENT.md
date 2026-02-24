# 部署指南

本文档介绍如何在生产环境中部署 MCP Proxy 和反向连接器。

## 目录

- [部署架构](#部署架构)
- [系统要求](#系统要求)
- [Docker 部署](#docker-部署)
- [Systemd 部署](#systemd-部署)
- [Nginx 反向代理](#nginx-反向代理)
- [安全加固](#安全加固)
- [监控和日志](#监控和日志)

## 部署架构

### 推荐架构

```
                     Internet
                        |
                   [Nginx/Caddy]
                     (SSL/TLS)
                        |
                  [MCP Proxy Server]
                   (公网服务器)
                  /            \
          [Direct Backend]   [WebSocket]
             (可选)               |
                         [Reverse Connector]
                            (内网环境)
                                |
                          [Local MCP Server]
```

### 网络要求

- **代理服务器**：需要公网 IP 或域名，开放 80/443 端口
- **反向连接器**：只需要能访问代理服务器，不需要公网 IP
- **客户端**：需要能访问代理服务器

## 系统要求

### 最低配置

- **CPU**: 1 核
- **内存**: 512MB
- **磁盘**: 1GB
- **操作系统**: Linux (Ubuntu 20.04+, CentOS 7+, Debian 10+)
- **Python**: 3.10+

### 推荐配置

- **CPU**: 2 核+
- **内存**: 2GB+
- **磁盘**: 10GB+
- **网络**: 稳定的公网连接

## Docker 部署

### 1. 准备 Dockerfile

#### 代理服务器 Dockerfile

```dockerfile
# Dockerfile.proxy
FROM python:3.11-slim

# 设置工作目录
WORKDIR /app

# 安装依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制源码
COPY src/ ./src/
COPY config/.env.example ./.env

# 暴露端口
EXPOSE 10086

# 健康检查
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD python -c "import httpx; httpx.get('http://localhost:10086/health')"

# 启动命令
CMD ["python", "-m", "src.proxy"]
```

#### 连接器 Dockerfile

```dockerfile
# Dockerfile.connector
FROM python:3.11-slim

WORKDIR /app

# 只安装连接器需要的依赖
RUN pip install --no-cache-dir \
    websockets==12.0 \
    pyyaml==6.0.1 \
    httpx==0.27.0

# 复制源码
COPY src/connector.py ./src/
COPY src/__init__.py ./src/
COPY config/connector_config.yaml.example ./config/

# 启动命令
CMD ["python", "-m", "src.connector", "--config", "config/connector_config.yaml"]
```

### 2. 构建镜像

```bash
# 构建代理服务器镜像
docker build -f Dockerfile.proxy -t mcp-proxy:latest .

# 构建连接器镜像
docker build -f Dockerfile.connector -t mcp-connector:latest .
```

### 3. 运行容器

#### 代理服务器

```bash
# 创建 .env 文件
cat > .env << EOF
HOST=0.0.0.0
PORT=10086
DEFAULT_BACKEND_URL=http://127.0.0.1:9012
ENABLE_REVERSE_CONNECTOR=true
CONNECTOR_TOKENS=secure-token-1,secure-token-2
LOG_LEVEL=INFO
EOF

# 运行容器
docker run -d \
  --name mcp-proxy \
  --restart unless-stopped \
  -p 10086:10086 \
  -v $(pwd)/.env:/app/.env:ro \
  mcp-proxy:latest
```

#### 连接器

```bash
# 创建配置文件
cat > connector_config.yaml << EOF
proxy_url: ws://your-proxy-server.com:10086/ws/connector
backend_id: my-backend-1
token: secure-token-1
local_mcp_url: http://host.docker.internal:9012
EOF

# 运行容器（使用 host 网络访问本地 MCP Server）
docker run -d \
  --name mcp-connector \
  --restart unless-stopped \
  --network host \
  -v $(pwd)/connector_config.yaml:/app/config/connector_config.yaml:ro \
  mcp-connector:latest
```

### 4. Docker Compose

创建 `docker-compose.yml`：

```yaml
version: '3.8'

services:
  proxy:
    build:
      context: .
      dockerfile: Dockerfile.proxy
    container_name: mcp-proxy
    restart: unless-stopped
    ports:
      - "10086:10086"
    volumes:
      - ./.env:/app/.env:ro
    healthcheck:
      test: ["CMD", "python", "-c", "import httpx; httpx.get('http://localhost:10086/health')"]
      interval: 30s
      timeout: 3s
      retries: 3
    logging:
      driver: "json-file"
      options:
        max-size: "10m"
        max-file: "3"

  connector:
    build:
      context: .
      dockerfile: Dockerfile.connector
    container_name: mcp-connector
    restart: unless-stopped
    network_mode: host
    volumes:
      - ./connector_config.yaml:/app/config/connector_config.yaml:ro
    depends_on:
      - proxy
    logging:
      driver: "json-file"
      options:
        max-size: "10m"
        max-file: "3"
```

启动：

```bash
docker-compose up -d
```

## Systemd 部署

### 1. 创建服务用户

```bash
sudo useradd -r -s /bin/false mcp-proxy
```

### 2. 安装应用

```bash
# 部署到 /opt
sudo mkdir -p /opt/mcp-proxy
sudo cp -r . /opt/mcp-proxy/
sudo chown -R mcp-proxy:mcp-proxy /opt/mcp-proxy

# 安装依赖
cd /opt/mcp-proxy
sudo -u mcp-proxy python3 -m venv .venv
sudo -u mcp-proxy .venv/bin/pip install -r requirements.txt
```

### 3. 创建 Systemd 服务

#### 代理服务器服务

```ini
# /etc/systemd/system/mcp-proxy.service
[Unit]
Description=MCP Proxy Server
After=network.target

[Service]
Type=simple
User=mcp-proxy
Group=mcp-proxy
WorkingDirectory=/opt/mcp-proxy
Environment="PATH=/opt/mcp-proxy/.venv/bin"
ExecStart=/opt/mcp-proxy/.venv/bin/python -m src.proxy
Restart=always
RestartSec=10

# 日志
StandardOutput=journal
StandardError=journal

# 安全加固
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=/opt/mcp-proxy

[Install]
WantedBy=multi-user.target
```

#### 连接器服务

```ini
# /etc/systemd/system/mcp-connector@.service
[Unit]
Description=MCP Connector (%i)
After=network.target mcp-proxy.service

[Service]
Type=simple
User=mcp-proxy
Group=mcp-proxy
WorkingDirectory=/opt/mcp-proxy
Environment="PATH=/opt/mcp-proxy/.venv/bin"
ExecStart=/opt/mcp-proxy/.venv/bin/python -m src.connector --config /opt/mcp-proxy/config/%i.yaml
Restart=always
RestartSec=10

# 日志
StandardOutput=journal
StandardError=journal

# 安全加固
NoNewPrivileges=true
PrivateTmp=true

[Install]
WantedBy=multi-user.target
```

### 4. 启动服务

```bash
# 重载 systemd
sudo systemctl daemon-reload

# 启动代理
sudo systemctl enable --now mcp-proxy

# 启动连接器（假设配置文件名为 office.yaml）
sudo systemctl enable --now mcp-connector@office

# 查看状态
sudo systemctl status mcp-proxy
sudo systemctl status mcp-connector@office

# 查看日志
sudo journalctl -u mcp-proxy -f
sudo journalctl -u mcp-connector@office -f
```

## Nginx 反向代理

### 配置 HTTPS/WSS

```nginx
# /etc/nginx/sites-available/mcp-proxy
server {
    listen 80;
    server_name proxy.example.com;
    
    # 重定向到 HTTPS
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name proxy.example.com;
    
    # SSL 证书
    ssl_certificate /etc/letsencrypt/live/proxy.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/proxy.example.com/privkey.pem;
    
    # SSL 配置
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers HIGH:!aNULL:!MD5;
    ssl_prefer_server_ciphers on;
    
    # SSE 和 WebSocket 通用配置
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    
    # SSE 端点
    location /sse {
        proxy_pass http://127.0.0.1:10086;
        
        # SSE 特定配置
        proxy_set_header Connection '';
        proxy_buffering off;
        proxy_cache off;
        chunked_transfer_encoding off;
        
        # 超时设置
        proxy_read_timeout 24h;
        proxy_send_timeout 24h;
    }
    
    # WebSocket 端点
    location /ws/ {
        proxy_pass http://127.0.0.1:10086;
        
        # WebSocket 升级
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        
        # 超时设置
        proxy_read_timeout 24h;
        proxy_send_timeout 24h;
    }
    
    # 其他 HTTP 端点
    location / {
        proxy_pass http://127.0.0.1:10086;
        
        # 超时设置
        proxy_read_timeout 300s;
        proxy_send_timeout 300s;
    }
}
```

启用配置：

```bash
sudo ln -s /etc/nginx/sites-available/mcp-proxy /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

### 使用 Let's Encrypt

```bash
# 安装 certbot
sudo apt install certbot python3-certbot-nginx

# 获取证书
sudo certbot --nginx -d proxy.example.com

# 自动续期
sudo certbot renew --dry-run
```

## 安全加固

### 1. 防火墙配置

```bash
# 只开放必要端口
sudo ufw allow 22/tcp    # SSH
sudo ufw allow 80/tcp    # HTTP
sudo ufw allow 443/tcp   # HTTPS
sudo ufw enable
```

### 2. Token 认证

强制使用 Token 认证：

```bash
# .env
CONNECTOR_TOKENS=$(openssl rand -hex 32),$(openssl rand -hex 32)
```

### 3. 后端白名单

```bash
# .env
ALLOWED_BACKENDS=http://127.0.0.1:9012,http://trusted-server.internal:3000
```

### 4. 限流

使用 Nginx 限流：

```nginx
http {
    limit_req_zone $binary_remote_addr zone=api:10m rate=10r/s;
    
    server {
        location / {
            limit_req zone=api burst=20 nodelay;
            proxy_pass http://127.0.0.1:10086;
        }
    }
}
```

## 监控和日志

### 1. 健康检查

```bash
# 添加到 crontab
*/5 * * * * curl -f http://localhost:10086/health || systemctl restart mcp-proxy
```

### 2. 日志轮转

```bash
# /etc/logrotate.d/mcp-proxy
/var/log/mcp-proxy/*.log {
    daily
    rotate 14
    compress
    delaycompress
    notifempty
    create 0640 mcp-proxy mcp-proxy
    sharedscripts
    postrotate
        systemctl reload mcp-proxy > /dev/null
    endscript
}
```

### 3. Prometheus 监控

在 `src/proxy.py` 中添加 metrics 端点：

```python
from prometheus_client import Counter, Histogram, generate_latest

request_counter = Counter('mcp_requests_total', 'Total requests')
response_time = Histogram('mcp_response_seconds', 'Response time')

@app.get("/metrics")
async def metrics():
    return Response(generate_latest(), media_type="text/plain")
```

### 4. 查看日志

```bash
# Systemd 日志
sudo journalctl -u mcp-proxy -f
sudo journalctl -u mcp-connector@office -f

# Docker 日志
docker logs -f mcp-proxy
docker logs -f mcp-connector
```

## 故障排查

### 常见问题

1. **连接器无法连接代理**
   - 检查网络连接
   - 验证 Token 是否正确
   - 查看防火墙规则

2. **SSE 连接断开**
   - 增加 Nginx/代理超时时间
   - 检查网络稳定性
   - 启用心跳机制

3. **性能问题**
   - 增加系统资源
   - 优化会话超时设置
   - 使用连接池

详细问题请参考 [GitHub Issues](https://github.com/hyx-cn/mcp-proxy/issues)。
