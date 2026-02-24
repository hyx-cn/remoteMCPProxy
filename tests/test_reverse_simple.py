#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
简单的反向连接器测试脚本
"""

import asyncio
import httpx
import json


async def test_reverse_connector():
    """测试反向连接器"""
    
    proxy_url = "http://127.0.0.1:10086"
    backend_id = "test-server-1"
    
    print("=" * 60)
    print("🧪 反向连接器简单测试")
    print("=" * 60)
    print()
    
    async with httpx.AsyncClient(timeout=60.0) as client:
        # 1. 检查代理状态
        print("1️⃣ 检查代理服务器...")
        try:
            response = await client.get(f"{proxy_url}/health")
            health = response.json()
            print(f"✅ 代理状态: {health['status']}")
            print(f"   反向连接器数: {health['stats']['reverse_connectors']}")
            print()
        except Exception as e:
            print(f"❌ 代理服务器不可用: {e}")
            return
        
        # 2. 查看反向连接器列表
        print("2️⃣ 查看反向连接器...")
        response = await client.get(f"{proxy_url}/connectors")
        connectors = response.json()
        print(f"   连接器数量: {connectors['count']}")
        
        if backend_id in connectors['connectors']:
            print(f"   ✅ 找到连接器: {backend_id}")
            connector_info = connectors['connectors'][backend_id]
            print(f"      状态: {'在线' if connector_info['is_active'] else '离线'}")
            print(f"      连接时间: {connector_info['connected_at']}")
        else:
            print(f"   ❌ 未找到连接器: {backend_id}")
            print(f"   可用的连接器: {list(connectors['connectors'].keys())}")
            return
        print()
        
        # 3. 连接 SSE
        print(f"3️⃣ 连接到反向 SSE (backend_id={backend_id})...")
        async with client.stream(
            'GET',
            f'{proxy_url}/sse?backend_id={backend_id}',
            headers={'Accept': 'text/event-stream'},
            timeout=None
        ) as sse_response:
            print(f"   ✅ SSE 连接成功")
            
            # 监听所有消息
            session_id = None
            tools_found = False
            
            async for line in sse_response.aiter_lines():
                if line.startswith('data:'):
                    data = line.split('data:', 1)[1].strip()
                    
                    # 提取 session_id
                    if session_id is None and 'session_id=' in data:
                        import re
                        match = re.search(r'session_id=([a-f0-9-]+)', data)
                        if match:
                            session_id = match.group(1)
                            print(f"   ✅ Session ID: {session_id}")
                            print()
                            
                            # 发送 tools/list
                            print("4️⃣ 发送 tools/list 请求...")
                            await client.post(
                                f'{proxy_url}/messages?session_id={session_id}',
                                json={
                                    "jsonrpc": "2.0",
                                    "id": 1,
                                    "method": "tools/list"
                                }
                            )
                            print("   ✅ 请求已发送")
                            print()
                            print("5️⃣ 监听响应...")
                            continue
                    
                    # 解析响应
                    try:
                        msg = json.loads(data)
                        if 'result' in msg and 'tools' in msg.get('result', {}):
                            tools = msg['result']['tools']
                            print(f"   📨 收到 tools/list 响应:")
                            print(f"      工具数: {len(tools)}")
                            for tool in tools:
                                print(f"         - {tool['name']}: {tool['description']}")
                            tools_found = True
                            break
                    except json.JSONDecodeError:
                        pass
            
            print()
            if tools_found:
                print("=" * 60)
                print("✅ 测试成功完成！")
                print("=" * 60)
            else:
                print("⚠️  未收到工具列表响应")


if __name__ == "__main__":
    asyncio.run(test_reverse_connector())
