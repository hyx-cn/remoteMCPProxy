#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MCP Connector - 反向连接器
连接内网 MCP Server 并通过 WebSocket 连接到代理服务器
"""

import asyncio
import json
import logging
import signal
import sys
import yaml
import argparse
from pathlib import Path
from typing import Optional, Dict
from datetime import datetime
import httpx
import websockets

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class MCPConnector:
    """MCP 反向连接器"""
    
    def __init__(self, config: Dict):
        self.config = config
        self.proxy_url = config['proxy_url']
        self.backend_id = config['backend_id']
        self.token = config['token']
        self.local_mcp_url = config['local_mcp_url']
        self.reconnect_interval = config.get('reconnect_interval', 5)
        self.heartbeat_interval = config.get('heartbeat_interval', 30)
        
        self.websocket = None
        self.http_client = httpx.AsyncClient(timeout=30.0)
        self.running = False
        # 会话映射：proxy_session_id -> local_session_id
        self.session_mapping: Dict[str, str] = {}
        
        # 活跃的 SSE 监听任务
        self.sse_tasks: Dict[str, asyncio.Task] = {}
        
    async def connect_to_proxy(self):
        """连接到代理服务器"""
        logger.info(f"连接到代理服务器: {self.proxy_url}")
        
        try:
            # 连接到 WebSocket
            self.websocket = await websockets.connect(self.proxy_url)
            logger.info("✅ WebSocket 连接成功")
            return True
        except Exception as e:
            logger.error(f"❌ 连接失败: {e}")
            return False
    
    async def register(self):
        """向代理服务器注册"""
        register_msg = {
            'type': 'register',
            'backend_id': self.backend_id,
            'token': self.token,
            'metadata': {
                'version': '1.0.0',
                'local_mcp_url': self.local_mcp_url,
                'timestamp': datetime.now().isoformat()
            }
        }
        
        logger.info(f"发送注册消息: backend_id={self.backend_id}")
        await self.websocket.send(json.dumps(register_msg))
        
        # 等待注册响应
        response = await self.websocket.recv()
        response_data = json.loads(response)
        
        if response_data.get('type') == 'register_success':
            logger.info(f"✅ 注册成功: {response_data.get('message')}")
            return True
        else:
            logger.error(f"❌ 注册失败: {response_data.get('message')}")
            return False
    
    async def listen_to_local_mcp_session(self, proxy_session_id: str):
        """为特定的代理会话监听本地 MCP Server 的 SSE 响应"""
        logger.info(f"[{proxy_session_id}] 📡 创建本地 MCP SSE 连接...")
        
        try:
            # 创建新的 SSE 连接
            async with self.http_client.stream(
                'GET',
                f'{self.local_mcp_url}/sse',
                headers={'Accept': 'text/event-stream'},
                timeout=None
            ) as response:
                
                if response.status_code != 200:
                    logger.error(f"[{proxy_session_id}] ❌ SSE 连接失败，状态码: {response.status_code}")
                    return
                
                logger.info(f"[{proxy_session_id}] ✅ 本地 SSE 连接成功，开始监听响应...")
                local_session_id = None
                message_count = 0
                
                # 读取 SSE 流
                async for line in response.aiter_lines():
                    if not line.strip():
                        continue
                    
                    # 提取本地 session_id
                    if local_session_id is None and line.startswith('data:'):
                        data = line.split('data:', 1)[1].strip()
                        if 'session_id=' in data:
                            import re
                            match = re.search(r'session_id=([a-f0-9-]+)', data)
                            if match:
                                local_session_id = match.group(1)
                                logger.info(f"[{proxy_session_id}] 🔑 获取本地 session_id: {local_session_id}")
                                # 保存映射
                                if proxy_session_id not in self.session_mapping:
                                    self.session_mapping[proxy_session_id] = local_session_id
                    
                    # 记录接收到的事件
                    if line.startswith('event:'):
                        event_name = line.split('event:', 1)[1].strip()
                        logger.info(f"[{proxy_session_id}] 📨 收到 SSE 事件: {event_name}")
                    elif line.startswith('data:'):
                        message_count += 1
                        data = line.split('data:', 1)[1].strip()
                        # 尝试解析为 JSON 并显示关键信息
                        try:
                            msg = json.loads(data)
                            if 'method' in msg:
                                logger.info(f"[{proxy_session_id}] 📤 转发通知: {msg['method']}")
                            elif 'result' in msg:
                                logger.info(f"[{proxy_session_id}] 📤 转发响应: id={msg.get('id')}, 有结果数据")
                            elif 'error' in msg:
                                logger.warning(f"[{proxy_session_id}] ⚠️  转发错误: {msg.get('error')}")
                            else:
                                logger.info(f"[{proxy_session_id}] 📤 转发数据: {data[:100]}...")
                        except json.JSONDecodeError:
                            logger.info(f"[{proxy_session_id}] 📤 转发非JSON数据: {data[:100]}...")
                    
                    # 转发所有 SSE 事件到代理
                    forward_msg = {
                        'type': 'response',
                        'backend_id': self.backend_id,
                        'session_id': proxy_session_id,
                        'data': line
                    }
                    await self.websocket.send(json.dumps(forward_msg))
                    
                logger.info(f"[{proxy_session_id}] 🔚 SSE 流结束，共转发 {message_count} 条消息")
                    
        except Exception as e:
            logger.error(f"[{proxy_session_id}] ❌ 监听本地 MCP 时出错: {e}")
    
    
    async def listen_to_proxy(self):
        """监听来自代理服务器的请求"""
        logger.info("👂 开始监听代理服务器请求...")
        
        request_count = 0
        
        while self.running:
            try:
                message = await self.websocket.recv()
                message_data = json.loads(message)
                
                msg_type = message_data.get('type')
                
                if msg_type == 'request':
                    request_count += 1
                    logger.info(f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
                    logger.info(f"📨 收到第 {request_count} 个请求")
                    # 转发请求到本地 MCP Server
                    await self.forward_to_local_mcp(message_data)
                    logger.info(f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
                elif msg_type == 'ping':
                    # 心跳响应
                    await self.websocket.send(json.dumps({'type': 'pong'}))
                    logger.debug("💓 收到心跳ping，已回复pong")
                elif msg_type == 'close':
                    # 服务器请求关闭
                    logger.info("🛑 收到服务器关闭请求")
                    self.running = False
                    break
                else:
                    logger.warning(f"⚠️  未知消息类型: {msg_type}")
                    
            except websockets.exceptions.ConnectionClosed:
                logger.warning("🔌 WebSocket 连接关闭")
                break
            except Exception as e:
                logger.error(f"❌ 处理代理消息时出错: {e}")
                import traceback
                logger.error(f"错误堆栈:\n{traceback.format_exc()}")
                await asyncio.sleep(1)
        
        logger.info(f"📊 监听结束，共处理 {request_count} 个请求")
    
    async def forward_to_local_mcp(self, message_data: Dict):
        """将代理的请求转发到本地 MCP Server"""
        try:
            request_data = message_data.get('data')
            proxy_session_id = message_data.get('session_id')
            
            method = request_data.get('method', 'unknown')
            request_id = request_data.get('id', 'N/A')
            
            logger.info(f"[{proxy_session_id}] 📥 收到代理请求: method={method}, id={request_id}")
            
            # 如果是第一次请求这个会话，启动 SSE 监听
            if proxy_session_id not in self.sse_tasks:
                logger.info(f"[{proxy_session_id}] 🚀 启动 SSE 监听任务...")
                task = asyncio.create_task(self.listen_to_local_mcp_session(proxy_session_id))
                self.sse_tasks[proxy_session_id] = task
                # 等待一下让 SSE 连接建立
                await asyncio.sleep(0.5)
            
            # 获取本地 session_id
            local_session_id = self.session_mapping.get(proxy_session_id)
            
            # 构造本地 MCP Server 的 URL
            if local_session_id:
                url = f'{self.local_mcp_url}/messages/?session_id={local_session_id}'
                logger.info(f"[{proxy_session_id}] 🔗 使用本地 session_id: {local_session_id}")
            else:
                url = f'{self.local_mcp_url}/messages'
                logger.info(f"[{proxy_session_id}] 🆕 首次请求，创建新会话")
            
            # 显示请求详情
            logger.info(f"[{proxy_session_id}] ➡️  POST {url}")
            logger.info(f"[{proxy_session_id}] 📝 请求体: {json.dumps(request_data, ensure_ascii=False)[:200]}...")
            
            # POST 到本地 MCP Server
            response = await self.http_client.post(
                url,
                json=request_data,
                headers={'Content-Type': 'application/json'}
            )
            
            if response.status_code == 202:
                logger.info(f"[{proxy_session_id}] ✅ 本地 MCP 已接受请求 (202 Accepted)")
                logger.info(f"[{proxy_session_id}] ⏳ 等待 SSE 流返回响应...")
            else:
                logger.warning(f"[{proxy_session_id}] ⚠️  本地 MCP 响应状态: {response.status_code}")
            
        except Exception as e:
            logger.error(f"[{proxy_session_id}] ❌ 转发到本地 MCP 时出错: {e}")
            import traceback
            logger.error(f"[{proxy_session_id}] 错误堆栈:\n{traceback.format_exc()}")
            # 发送错误响应
            error_msg = {
                'type': 'error',
                'backend_id': self.backend_id,
                'session_id': proxy_session_id,
                'error': str(e)
            }
            await self.websocket.send(json.dumps(error_msg))
    
    async def heartbeat(self):
        """发送心跳"""
        while self.running:
            try:
                await asyncio.sleep(self.heartbeat_interval)
                if self.websocket:
                    ping_msg = {
                        'type': 'ping',
                        'backend_id': self.backend_id,
                        'timestamp': datetime.now().isoformat()
                    }
                    await self.websocket.send(json.dumps(ping_msg))
                    logger.debug("发送心跳")
            except Exception as e:
                logger.error(f"发送心跳失败: {e}")
    
    async def run(self):
        """主运行循环"""
        self.running = True
        
        while self.running:
            try:
                # 连接到代理服务器
                if not await self.connect_to_proxy():
                    logger.info(f"等待 {self.reconnect_interval} 秒后重试...")
                    await asyncio.sleep(self.reconnect_interval)
                    continue
                
                # 注册
                if not await self.register():
                    logger.info("注册失败，等待重试...")
                    await asyncio.sleep(self.reconnect_interval)
                    continue
                
                # 启动任务
                tasks = [
                    asyncio.create_task(self.listen_to_proxy()),
                    asyncio.create_task(self.heartbeat())
                ]
                
                # 等待任何任务完成或出错
                done, pending = await asyncio.wait(
                    tasks,
                    return_when=asyncio.FIRST_COMPLETED
                )
                
                # 取消其他任务
                for task in pending:
                    task.cancel()
                
                # 检查错误
                for task in done:
                    if task.exception():
                        logger.error(f"任务异常: {task.exception()}")
                
                # 如果连接断开，重新连接
                if self.running:
                    logger.info(f"连接断开，{self.reconnect_interval} 秒后重新连接...")
                    await asyncio.sleep(self.reconnect_interval)
                
            except KeyboardInterrupt:
                logger.info("收到中断信号，正在关闭...")
                self.running = False
                break
            except Exception as e:
                logger.error(f"运行时错误: {e}")
                await asyncio.sleep(self.reconnect_interval)
        
        # 清理
        await self.cleanup()
    
    async def cleanup(self):
        """清理资源"""
        logger.info("清理资源...")
        
        # 取消所有 SSE 监听任务
        for session_id, task in self.sse_tasks.items():
            if not task.done():
                task.cancel()
                logger.info(f"取消 SSE 任务: {session_id}")
        
        if self.websocket and not self.websocket.closed:
            await self.websocket.close()
        
        await self.http_client.aclose()
        
        logger.info("✅ 资源清理完成")


def load_config(config_path: str) -> Dict:
    """加载配置文件"""
    config_file = Path(config_path)
    
    if not config_file.exists():
        logger.error(f"配置文件不存在: {config_path}")
        sys.exit(1)
    
    with open(config_file, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)
    
    # 验证必需配置
    required_fields = ['proxy_url', 'backend_id', 'token', 'local_mcp_url']
    for field in required_fields:
        if field not in config:
            logger.error(f"配置文件缺少必需字段: {field}")
            sys.exit(1)
    
    return config


async def main_async():
    """异步主函数"""
    parser = argparse.ArgumentParser(description='MCP 反向连接器')
    parser.add_argument(
        '--config',
        '-c',
        default='config/connector_config.yaml',
        help='配置文件路径 (默认: config/connector_config.yaml)'
    )
    args = parser.parse_args()
    
    # 加载配置
    config = load_config(args.config)
    
    # 创建连接器
    connector = MCPConnector(config)
    
    # 设置信号处理
    def signal_handler(sig, frame):
        logger.info("收到终止信号，正在关闭...")
        connector.running = False
    
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # 运行连接器
    logger.info("=" * 60)
    logger.info("🚀 MCP Connector 启动")
    logger.info("=" * 60)
    logger.info(f"Backend ID: {connector.backend_id}")
    logger.info(f"Proxy URL: {connector.proxy_url}")
    logger.info(f"Local MCP: {connector.local_mcp_url}")
    logger.info("=" * 60)
    
    await connector.run()


def main():
    """主函数入口"""
    asyncio.run(main_async())


if __name__ == '__main__':
    main()
