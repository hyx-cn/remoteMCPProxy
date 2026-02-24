#!/bin/bash
# 完整测试反向连接器的 tools/list 功能

echo "🧪 测试反向连接器 - tools/list"
echo "================================"
echo ""

# 1. 连接SSE并获取session_id
echo "1️⃣ 连接 SSE 流..."
{
    curl -N "http://127.0.0.1:10086/sse?backend_id=test-server-1" 2>&1 | while read line; do
        echo "$line"
        if echo "$line" | grep -q "session_id="; then
            SESSION_ID=$(echo "$line" | grep -o 'session_id=[a-f0-9-]*' | cut -d= -f2)
            echo "$SESSION_ID" > /tmp/reverse_session_id.txt
            break
        fi
    done
} &
SSE_PID=$!

sleep 2

# 2. 读取 session_id
if [ -f /tmp/reverse_session_id.txt ]; then
    SESSION_ID=$(cat /tmp/reverse_session_id.txt)
    echo "✅ 获取到 Session ID: $SESSION_ID"
else
    echo "❌ 未能获取 session_id"
    kill $SSE_PID 2>/dev/null
    exit 1
fi
echo ""

# 3. 发送 initialize
echo "2️⃣ 发送 initialize 请求..."
curl -X POST "http://127.0.0.1:10086/messages?session_id=$SESSION_ID" \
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
    }' -s

echo ""
echo "等待 2 秒..."
sleep 2
echo ""

# 4. 发送 tools/list
echo "3️⃣ 发送 tools/list 请求..."
curl -X POST "http://127.0.0.1:10086/messages?session_id=$SESSION_ID" \
    -H "Content-Type: application/json" \
    -d '{
        "jsonrpc": "2.0",
        "id": 2,
        "method": "tools/list"
    }' -s

echo ""
echo ""
echo "4️⃣ 等待 3 秒后检查日志..."
sleep 3

# 清理
kill $SSE_PID 2>/dev/null
rm -f /tmp/reverse_session_id.txt

echo ""
echo "✅ 测试完成！"
echo "请检查终端 2 的日志查看详细消息流转"
