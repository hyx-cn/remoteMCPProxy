#!/bin/bash
# 快速测试 MCP Proxy 完整流程

echo "🧪 MCP Proxy 快速测试"
echo "===================="
echo ""

# 1. 测试后端服务器
echo "1️⃣ 测试后端 MCP Server (9012)..."
curl -s http://127.0.0.1:9012/sse > /tmp/sse_test.txt 2>&1 &
SSE_PID=$!
sleep 1
kill $SSE_PID 2>/dev/null
if grep -q "endpoint" /tmp/sse_test.txt; then
    echo "   ✅ 后端服务器正常"
else
    echo "   ❌ 后端服务器异常"
    cat /tmp/sse_test.txt | head -5
fi
echo ""

# 2. 测试代理服务器
echo "2️⃣ 测试代理服务器 (9901)..."
STATUS=$(curl -s http://127.0.0.1:9901/)
if echo "$STATUS" | grep -q "MCP Proxy Server"; then
    echo "   ✅ 代理服务器正常"
    echo "$STATUS" | python3 -m json.tool 2>/dev/null || echo "$STATUS"
else
    echo "   ❌ 代理服务器异常"
fi
echo ""

# 3. 测试代理转发 - 在后台启动 SSE 连接
echo "3️⃣ 测试代理转发功能..."
echo "   连接代理 SSE..."
curl -N "http://127.0.0.1:9901/sse?backend=http://127.0.0.1:9012" > /tmp/proxy_sse.txt 2>&1 &
PROXY_SSE_PID=$!

sleep 2

# 从输出中提取 session_id
SESSION_ID=$(grep -o 'session_id=[a-f0-9-]*' /tmp/proxy_sse.txt | head -1 | cut -d= -f2)

if [ -n "$SESSION_ID" ]; then
    echo "   ✅ 获取 session_id: $SESSION_ID"
    
    # 发送测试请求
    echo "   发送 initialize 请求..."
    RESPONSE=$(curl -s -X POST "http://127.0.0.1:9901/messages?session_id=$SESSION_ID" \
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
    
    if echo "$RESPONSE" | grep -q "accepted"; then
        echo "   ✅ 请求发送成功"
    else
        echo "   ⚠️ 请求响应: $RESPONSE"
    fi
    
    # 等待响应
    sleep 2
    
    # 检查是否收到响应
    if grep -q "result" /tmp/proxy_sse.txt; then
        echo "   ✅ 收到后端响应"
        echo ""
        echo "   最近的 SSE 消息:"
        tail -10 /tmp/proxy_sse.txt | grep "data:" | head -3
    else
        echo "   ⏳ 等待响应中..."
        tail -5 /tmp/proxy_sse.txt
    fi
else
    echo "   ❌ 未能获取 session_id"
    tail -10 /tmp/proxy_sse.txt
fi

# 清理
kill $PROXY_SSE_PID 2>/dev/null

echo ""
echo "===================="
echo "✅ 测试完成！"
echo ""
echo "📊 服务状态:"
echo "   后端 MCP Server: http://127.0.0.1:9012"
echo "   代理服务器:       http://127.0.0.1:9901"
echo ""
echo "📝 手动测试命令:"
echo "   curl -N 'http://127.0.0.1:9901/sse?backend=http://127.0.0.1:9012'"
