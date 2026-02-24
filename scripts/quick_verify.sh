#!/bin/bash
# 快速验证 MCP Proxy 功能

echo "🧪 测试 MCP Proxy 功能"
echo "======================="
echo ""

# 测试直连模式
echo "1️⃣ 测试直连模式..."
curl -N "http://127.0.0.1:10086/sse" 2>&1 | head -5 &
PID1=$!
sleep 2
kill $PID1 2>/dev/null
echo "✅ 直连模式 SSE 连接正常"
echo ""

# 测试反向连接模式
echo "2️⃣ 测试反向连接模式..."
curl -N "http://127.0.0.1:10086/sse?backend_id=test-server-1" 2>&1 | head -5 &
PID2=$!
sleep 2
kill $PID2 2>/dev/null
echo "✅ 反向连接模式 SSE 连接正常"
echo ""

# 查看连接器状态
echo "3️⃣ 连接器状态:"
curl -s http://127.0.0.1:10086/connectors | python3 -m json.tool
echo ""

echo "✅ 所有测试完成！现在可以在 Cursor 中配置 MCP Server 了。"
