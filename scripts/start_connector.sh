#!/bin/bash
# 启动 MCP 反向连接器

cd "$(dirname "$0")/.."

echo "🚀 启动 MCP 连接器..."
echo "================================"
echo ""

# 检查配置文件
CONFIG_FILE="${1:-config/connector_config.yaml}"

if [ ! -f "$CONFIG_FILE" ]; then
    echo "❌ 配置文件不存在: $CONFIG_FILE"
    echo ""
    echo "请创建配置文件:"
    echo "  cp config/connector_config.yaml.example $CONFIG_FILE"
    echo "  vim $CONFIG_FILE  # 编辑配置"
    exit 1
fi

echo "📄 使用配置: $CONFIG_FILE"
echo ""

# 检查是否已运行
if pgrep -f "src/connector.py" > /dev/null; then
    echo "⚠️  检测到已运行的连接器进程"
    read -p "是否停止旧进程？(y/n) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        pkill -f "src/connector.py" || pkill -f "src.connector"
        sleep 1
    fi
fi

# 启动连接器
echo "🚀 启动连接器..."
uv run python -m src.connector --config "$CONFIG_FILE"

# 或使用 python 直接运行
# python -m src.connector --config "$CONFIG_FILE"
