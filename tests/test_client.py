#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MCP Proxy 测试客户端
模拟 Cursor/Claude Desktop 连接代理服务器
"""

import httpx
import json
import asyncio
import argparse
from typing import Optional


class MCPTestClient:
    """MCP 测试客户端"""
    
    def __init__(self, proxy_url: str, backend_url: str):
        self.proxy_url = proxy_url
        self.backend_url = backend_url
        self.session_id: Optional[str] = None
        self.client = httpx.AsyncClient(timeout=60.0)
    
    async def connect_sse(self):
        """连接到代理的 SSE 端点"""
        print(f"📡 连接代理 SSE: {self.proxy_url}/sse")
        print(f"🎯 后端服务器: {self.backend_url}")
        
        async with self.client.stream(
            'GET',
            f'{self.proxy_url}/sse?backend={self.backend_url}',
            headers={'Accept': 'text/event-stream'},
            timeout=None
        ) as response:
            print(f"✅ SSE 连接成功，状态码: {response.status_code}\n")
            
            # 读取 endpoint 事件获取 session_id
            async for line in response.aiter_lines():
                if not line.strip():
                    continue
                
                print(f"📥 收到: {line}")
                
                if line.startswith('event: endpoint'):
                    continue
                elif line.startswith('data:'):
                    data = line.split('data:', 1)[1].strip()
                    
                    # 提取 session_id
                    if '/messages' in data and 'session_id=' in data:
                        self.session_id = data.split('session_id=')[1].split('&')[0]
                        print(f"\n✨ 获取到会话ID: {self.session_id}\n")
                        break
            
            return response
    
    async def send_request(self, method: str, params: dict = None, request_id: int = 1):
        """发送 JSON-RPC 请求"""
        if not self.session_id:
            raise Exception("未连接 SSE，无法发送请求")
        
        request_data = {
            "jsonrpc": "2.0",
            "id": request_id,
            "method": method,
            "params": params or {}
        }
        
        print(f"📤 发送请求: {method}")
        print(f"   请求内容: {json.dumps(request_data, indent=2, ensure_ascii=False)}\n")
        
        response = await self.client.post(
            f'{self.proxy_url}/messages?session_id={self.session_id}',
            json=request_data,
            headers={'Content-Type': 'application/json'}
        )
        
        print(f"✅ 请求已发送，状态码: {response.status_code}")
        return response
    
    async def listen_responses(self, sse_response, count: int = 5):
        """监听 SSE 响应"""
        print(f"\n👂 监听响应（最多 {count} 条）...\n")
        
        received = 0
        async for line in sse_response.aiter_lines():
            if not line.strip():
                continue
            
            if line.startswith('data:'):
                data = line.split('data:', 1)[1].strip()
                try:
                    msg = json.loads(data)
                    print(f"📨 收到消息 #{received + 1}:")
                    print(json.dumps(msg, indent=2, ensure_ascii=False))
                    print()
                    received += 1
                    
                    if received >= count:
                        break
                except json.JSONDecodeError:
                    print(f"📝 原始数据: {data}\n")
            elif line.startswith(':'):
                # 心跳或注释
                print(f"💓 心跳: {line}")
    
    async def run_test(self):
        """运行完整测试流程"""
        print("=" * 60)
        print("🧪 MCP Proxy 测试客户端")
        print("=" * 60)
        print()
        
        try:
            # 1. 连接 SSE
            sse_response = await self.connect_sse()
            
            if not self.session_id:
                print("❌ 未能获取 session_id")
                return
            
            # 2. 发送 initialize 请求
            await asyncio.sleep(1)
            await self.send_request(
                "initialize",
                {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {
                        "name": "mcp-test-client",
                        "version": "1.0.0"
                    }
                },
                request_id=1
            )
            
            # 3. 监听响应
            await asyncio.sleep(1)
            await self.listen_responses(sse_response, count=3)
            
            # 4. 发送 tools/list 请求
            print("\n" + "-" * 60)
            await self.send_request("tools/list", {}, request_id=2)
            await asyncio.sleep(1)
            await self.listen_responses(sse_response, count=2)
            
            print("\n" + "=" * 60)
            print("✅ 测试完成！")
            print("=" * 60)
            
        except KeyboardInterrupt:
            print("\n\n⚠️ 测试中断")
        except Exception as e:
            print(f"\n❌ 测试失败: {e}")
            import traceback
            traceback.print_exc()
        finally:
            await self.client.aclose()


async def test_proxy_status(proxy_url: str):
    """测试代理服务器状态"""
    print("🔍 检查代理服务器状态...")
    
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(f"{proxy_url}/")
            data = response.json()
            
            print("\n📊 代理服务器状态:")
            print(json.dumps(data, indent=2, ensure_ascii=False))
            print()
            
            return True
        except Exception as e:
            print(f"❌ 无法连接到代理服务器: {e}")
            return False


async def main():
    parser = argparse.ArgumentParser(description="MCP Proxy 测试客户端")
    parser.add_argument(
        "--proxy",
        default="http://127.0.0.1:9901",
        help="代理服务器地址 (默认: http://127.0.0.1:9901)"
    )
    parser.add_argument(
        "--backend",
        default="http://127.0.0.1:9012",
        help="后端 MCP Server 地址 (默认: http://127.0.0.1:9012)"
    )
    parser.add_argument(
        "--status-only",
        action="store_true",
        help="仅检查状态，不运行测试"
    )
    
    args = parser.parse_args()
    
    # 检查代理状态
    if not await test_proxy_status(args.proxy):
        print("\n💡 提示: 请先启动代理服务器:")
        print("   uvicorn mcp_proxy:app --host 0.0.0.0 --port 8000")
        return
    
    if args.status_only:
        return
    
    # 运行完整测试
    client = MCPTestClient(args.proxy, args.backend)
    await client.run_test()


if __name__ == "__main__":
    asyncio.run(main())
