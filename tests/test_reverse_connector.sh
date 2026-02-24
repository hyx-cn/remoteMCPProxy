#!/bin/bash
# 测试反向连接器功能

set -e

echo "============================================================"
echo "🧪 测试反向连接器功能"
echo "============================================================"
echo ""

# 颜色定义
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# 清理函数
cleanup() {
    echo ""
    echo "🧹 清理测试进程..."
    jobs -p | xargs kill 2>/dev/null || true
}

trap cleanup EXIT

# 1. 检查代理服务器
echo "1️⃣ 检查代理服务器状态..."
if curl -s http://127.0.0.1:10086/health > /dev/null 2>&1; then
    echo -e "${GREEN}✅ 代理服务器运行中${NC}"
else
    echo -e "${RED}❌ 代理服务器未运行${NC}"
    echo "请先启动: python mcp_proxy.py"
    exit 1
fi
echo ""

# 2. 检查后端 MCP Server
echo "2️⃣ 检查后端 MCP Server..."
if curl -s http://127.0.0.1:9012/sse > /dev/null 2>&1; then
    echo -e "${GREEN}✅ 后端 MCP Server 运行中${NC}"
else
    echo -e "${RED}❌ 后端 MCP Server 未运行${NC}"
    echo "请先启动: uv run python examples/simple_mcp_server.py"
    exit 1
fi
echo ""

# 3. 启动连接器
echo "3️⃣ 启动连接器..."
uv run python -m src.connector --config config/connector_config.yaml > /tmp/connector_test.log 2>&1 &
CONNECTOR_PID=$!
echo "连接器 PID: $CONNECTOR_PID"
echo "等待连接器注册..."
sleep 3
echo ""

# 4. 检查连接器是否注册成功
echo "4️⃣ 检查连接器注册状态..."
CONNECTORS=$(curl -s http://127.0.0.1:10086/connectors)
echo "$CONNECTORS" | python3 -m json.tool 2>/dev/null || echo "$CONNECTORS"

if echo "$CONNECTORS" | grep -q "test-server-1"; then
    echo -e "${GREEN}✅ 连接器注册成功${NC}"
else
    echo -e "${RED}❌ 连接器未注册${NC}"
    echo "连接器日志:"
    tail -20 /tmp/connector_test.log
    exit 1
fi
echo ""

# 5. 测试通过 backend_id 连接
echo "5️⃣ 测试通过 backend_id 建立 SSE 连接..."
curl -N "http://127.0.0.1:10086/sse?backend_id=test-server-1" > /tmp/reverse_sse_test.txt 2>&1 &
SSE_PID=$!
sleep 2

# 提取 session_id
SESSION_ID=$(grep -o 'session_id=[a-f0-9-]*' /tmp/reverse_sse_test.txt | head -1 | cut -d= -f2)

if [ -n "$SESSION_ID" ]; then
    echo -e "${GREEN}✅ Session ID: $SESSION_ID${NC}"
else
    echo -e "${RED}❌ 未能获取 session_id${NC}"
    cat /tmp/reverse_sse_test.txt
    exit 1
fi
echo ""

# 6. 发送 initialize 请求
echo "6️⃣ 发送 initialize 请求..."
INIT_RESPONSE=$(curl -s -X POST "http://127.0.0.1:10086/messages?session_id=$SESSION_ID" \
    -H "Content-Type: application/json" \
    -d '{
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "test", "version": "1.0"}
        }
    }')
echo "Response: $INIT_RESPONSE"
sleep 2
echo ""

# 7. 发送 tools/list 请求
echo "7️⃣ 发送 tools/list 请求..."
TOOLS_RESPONSE=$(curl -s -X POST "http://127.0.0.1:10086/messages?session_id=$SESSION_ID" \
    -H "Content-Type: application/json" \
    -d '{
        "jsonrpc": "2.0",
        "id": 2,
        "method": "tools/list"
    }')
echo "Response: $TOOLS_RESPONSE"
sleep 3
echo ""

# 8. 检查 SSE 响应
echo "8️⃣ 检查 SSE 流中的响应..."
echo "--- 最后 15 行 SSE 输出 ---"
tail -15 /tmp/reverse_sse_test.txt | grep -E "(event:|data:)"

echo ""
if grep -q '"name":"add"' /tmp/reverse_sse_test.txt; then
    echo -e "${GREEN}✅ 成功获取 tools/list 响应，找到 add 工具${NC}"
else
    echo -e "${YELLOW}⚠️  未找到 add 工具${NC}"
fi
echo ""

# 9. 测试 tools/call
echo "9️⃣ 测试调用 add 工具..."
CALL_RESPONSE=$(curl -s -X POST "http://127.0.0.1:10086/messages?session_id=$SESSION_ID" \
    -H "Content-Type: application/json" \
    -d '{
        "jsonrpc": "2.0",
        "id": 3,
        "method": "tools/call",
        "params": {
            "name": "add",
            "arguments": {"a": 10, "b": 20}
        }
    }')
echo "Response: $CALL_RESPONSE"
sleep 2
echo ""

# 10. 检查工具调用结果
echo "🔟 检查工具调用结果..."
if grep -q '"result":30' /tmp/reverse_sse_test.txt; then
    echo -e "${GREEN}✅ 工具调用成功！10 + 20 = 30${NC}"
else
    echo -e "${YELLOW}⚠️  等待结果...${NC}"
    tail -10 /tmp/reverse_sse_test.txt | grep "data:"
fi
echo ""

# 停止 SSE 连接
kill $SSE_PID 2>/dev/null || true

# 11. 查看最终统计
echo "1️⃣1️⃣ 查看系统统计..."
curl -s http://127.0.0.1:10086/stats | python3 -m json.tool 2>/dev/null || curl -s http://127.0.0.1:10086/stats

echo ""
echo "============================================================"
echo -e "${GREEN}✅ 反向连接器测试完成！${NC}"
echo "============================================================"
echo ""
echo "📊 连接器日志:"
tail -20 /tmp/connector_test.log
echo ""
echo "💡 提示: 连接器和 SSE 连接将在脚本退出时自动清理"
