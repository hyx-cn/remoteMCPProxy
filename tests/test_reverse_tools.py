#!/usr/bin/env python3
"""测试反向连接器的 tools/list 功能"""

import asyncio
import httpx
import json
import re

async def test_reverse_tools():
    proxy_url = "http://127.0.0.1:10086"
    backend_id = "test-server-1"
    
    print("=" * 60)
    print("🧪 测试反向连接器 - tools/list")
    print("=" * 60)
    print()
    
    async with httpx.AsyncClient(timeout=60.0) as client:
        # 1. 连接 SSE
        print("1️⃣ 连接 SSE 流...")
        async with client.stream(
            'GET',
            f'{proxy_url}/sse?backend_id={backend_id}',
            headers={'Accept': 'text/event-stream'},
            timeout=None
        ) as sse_response:
            print("✅ SSE 连接成功")
            
            session_id = None
            initialize_done = False
            tools_list_done = False
            
            # 2. 读取 endpoint 事件
            async for line in sse_response.aiter_lines():
                if not line.strip():
                    continue
                
                print(f"📨 {line[:120]}...")
                
                # 提取 session_id
                if session_id is None and 'session_id=' in line:
                    match = re.search(r'session_id=([a-f0-9-]+)', line)
                    if match:
                        session_id = match.group(1)
                        print(f"✅ Session ID: {session_id}")
                        print()
                        
                        # 3. 发送 initialize
                        print("2️⃣ 发送 initialize 请求...")
                        await client.post(
                            f'{proxy_url}/messages?session_id={session_id}',
                            json={
                                "jsonrpc": "2.0",
                                "id": 1,
                                "method": "initialize",
                                "params": {
                                    "protocolVersion": "2024-11-05",
                                    "capabilities": {},
                                    "clientInfo": {"name": "test", "version": "1.0"}
                                }
                            }
                        )
                        print("✅ initialize 请求已发送")
                        print()
                        continue
                
                # 检查 initialize 响应
                if not initialize_done and line.startswith('data:'):
                    try:
                        data = line.split('data:', 1)[1].strip()
                        msg = json.loads(data)
                        if msg.get('id') == 1 and 'result' in msg:
                            print("3️⃣ ✅ 收到 initialize 响应")
                            print()
                            initialize_done = True
                            
                            # 4. 发送 tools/list
                            print("4️⃣ 发送 tools/list 请求...")
                            await client.post(
                                f'{proxy_url}/messages?session_id={session_id}',
                                json={
                                    "jsonrpc": "2.0",
                                    "id": 2,
                                    "method": "tools/list"
                                }
                            )
                            print("✅ tools/list 请求已发送")
                            print()
                            continue
                    except json.JSONDecodeError:
                        pass
                
                # 检查 tools/list 响应
                if initialize_done and not tools_list_done and line.startswith('data:'):
                    try:
                        data = line.split('data:', 1)[1].strip()
                        msg = json.loads(data)
                        if msg.get('id') == 2 and 'result' in msg:
                            print("5️⃣ ✅ 收到 tools/list 响应！")
                            tools = msg['result'].get('tools', [])
                            print(f"   工具数量: {len(tools)}")
                            for tool in tools:
                                print(f"   - {tool['name']}: {tool.get('description', 'N/A')}")
                            tools_list_done = True
                            print()
                            print("=" * 60)
                            print("✅ 测试成功！反向连接器工作正常！")
                            print("=" * 60)
                            break
                    except json.JSONDecodeError:
                        pass
            
            if not tools_list_done:
                print("⚠️  未收到完整响应")

if __name__ == "__main__":
    asyncio.run(test_reverse_tools())
