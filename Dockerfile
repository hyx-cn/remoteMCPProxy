# Dockerfile for MCP Proxy Server
FROM python:3.11-slim

LABEL maintainer="MCP Proxy Contributors"
LABEL description="MCP Proxy Server - Model Context Protocol Proxy"

# 设置工作目录
WORKDIR /app

# 复制依赖文件并安装
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制源码
COPY src/ ./src/
COPY config/.env.example ./.env

# 暴露端口
EXPOSE 10086

# 健康检查
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD python -c "import httpx; httpx.get('http://localhost:10086/health', timeout=2.0)" || exit 1

# 设置环境变量
ENV PYTHONUNBUFFERED=1
ENV HOST=0.0.0.0
ENV PORT=10086

# 启动命令
CMD ["python", "-m", "src.proxy"]
