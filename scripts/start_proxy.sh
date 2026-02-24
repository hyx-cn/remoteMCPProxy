#!/bin/bash
# 启动 MCP 代理服务器

cd "$(dirname "$0")/.."

echo "🚀 启动 MCP 代理服务器..."
echo "================================"
echo ""

# 检查配置文件
if [ ! -f ".env" ]; then
    echo "⚠️  未找到 .env 文件，复制示例配置..."
    cp config/.env.example .env
    echo "✅ 已创建 .env，请根据需要修改配置"
fi

# 检查端口
PORT=${PORT:-10086}
if lsof -i :$PORT > /dev/null 2>&1; then
    echo "⚠️  端口 $PORT 已被占用"
    echo "停止旧进程..."
    pkill -f "src/proxy.py" || pkill -f "src.proxy"
    sleep 1
fi

# 启动服务器
echo "🚀 启动代理服务器（端口 $PORT）..."
uv run python -m src.proxy

# 或使用 python 直接运行
# python -m src.proxy
