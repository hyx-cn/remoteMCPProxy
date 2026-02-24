#!/bin/bash
# 测试 tools/list 功能

echo "=== 测试 MCP Proxy tools/list 功能 ==="
echo ""

# 1. 连接 SSE 并获取 session_id
echo "1. 连接代理 SSE..."
curl -N "http://127.0.0.1:10086/sse?backend=http://127.0.0.1:9012" > /tmp/proxy_sse_test.txt 2>&1 &
SSE_PID=$!

sleep 2

# 提取 session_id
SESSION_ID=$(grep -o 'session_id=[a-f0-9-]*' /tmp/proxy_sse_test.txt | head -1 | cut -d= -f2)

if [ -n "$SESSION_ID" ]; then
    echo "✅ Session ID: $SESSION_ID"
    echo ""
    
    # 2. 发送 initialize 请求
    echo "2. 发送 initialize 请求..."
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
    
    # 3. 发送 tools/list 请求
    echo ""
    echo "3. 发送 tools/list 请求..."
    TOOLS_RESPONSE=$(curl -s -X POST "http://127.0.0.1:10086/messages?session_id=$SESSION_ID" \
        -H "Content-Type: application/json" \
        -d '{
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/list"
        }')
    echo "Response: $TOOLS_RESPONSE"
    sleep 3
    
    # 4. 检查 SSE 响应
    echo ""
    echo "4. 检查 SSE 流中的响应..."
    echo "--- SSE 输出（最后 20 行）---"
    tail -20 /tmp/proxy_sse_test.txt
    echo ""
    
    # 检查是否包含工具列表
    if grep -q "tools" /tmp/proxy_sse_test.txt; then
        echo "✅ 找到 tools 响应"
    else
        echo "❌ 未找到 tools 响应"
    fi
    
    if grep -q "add" /tmp/proxy_sse_test.txt; then
        echo "✅ 找到 add 工具"
    else
        echo "❌ 未找到 add 工具"
    fi
else
    echo "❌ 未能获取 session_id"
    echo "SSE 输出:"
    cat /tmp/proxy_sse_test.txt
fi

# 清理
kill $SSE_PID 2>/dev/null

echo ""
echo "=== 测试完成 ==="
