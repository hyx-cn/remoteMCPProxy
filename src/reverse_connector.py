#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Reverse Connector 管理模块
管理反向连接的后端和会话
"""

import asyncio
import json
import logging
from typing import Dict, Optional
from datetime import datetime
from fastapi import WebSocket

logger = logging.getLogger(__name__)


class ReverseConnector:
    """反向连接的后端管理器"""
    
    def __init__(self, backend_id: str, websocket: WebSocket, metadata: Dict = None):
        self.backend_id = backend_id
        self.websocket = websocket
        self.metadata = metadata or {}
        self.connected_at = datetime.now()
        self.last_activity = datetime.now()
        
        # 消息队列：从后端接收的消息
        self.message_queue = asyncio.Queue()
        
        # 会话管理：代理 session_id -> 后端 session_id
        self.session_mapping: Dict[str, str] = {}
        
        # 后端 session_id（从 SSE endpoint 事件中提取）
        self.backend_session_id: Optional[str] = None
        
        # 连接状态
        self.is_active = True
    
    async def send_to_backend(self, message: dict):
        """通过 WebSocket 发送消息到连接器"""
        try:
            await self.websocket.send_json(message)
            self.last_activity = datetime.now()
            logger.debug(f"[{self.backend_id}] 发送消息到连接器: {message.get('type')}")
        except Exception as e:
            logger.error(f"[{self.backend_id}] 发送消息失败: {e}")
            self.is_active = False
            raise
    
    async def receive_from_backend(self) -> dict:
        """从 WebSocket 接收消息"""
        try:
            message = await self.websocket.receive_json()
            self.last_activity = datetime.now()
            return message
        except Exception as e:
            logger.error(f"[{self.backend_id}] 接收消息失败: {e}")
            self.is_active = False
            raise
    
    async def listen_to_backend(self):
        """监听来自连接器的消息"""
        logger.info(f"[{self.backend_id}] 开始监听连接器消息")
        
        try:
            while self.is_active:
                message = await self.receive_from_backend()
                
                msg_type = message.get('type')
                
                if msg_type == 'response':
                    # 从连接器接收到的 MCP 响应
                    await self.message_queue.put(message.get('data'))
                    
                elif msg_type == 'ping':
                    # 心跳请求
                    await self.send_to_backend({'type': 'pong'})
                    
                elif msg_type == 'pong':
                    # 心跳响应
                    logger.debug(f"[{self.backend_id}] 收到心跳响应")
                    
                elif msg_type == 'error':
                    # 错误消息
                    logger.error(f"[{self.backend_id}] 连接器报错: {message.get('error')}")
                    await self.message_queue.put(f"data: {json.dumps({'error': message.get('error')})}")
                    
                else:
                    logger.warning(f"[{self.backend_id}] 未知消息类型: {msg_type}")
                    
        except Exception as e:
            logger.error(f"[{self.backend_id}] 监听连接器时出错: {e}")
            self.is_active = False
    
    async def forward_request(self, session_id: str, request_data: dict) -> int:
        """转发请求到连接器"""
        try:
            logger.info(f"[{self.backend_id}] 转发请求: {request_data.get('method')} (session: {session_id})")
            
            # 构造转发消息
            forward_msg = {
                'type': 'request',
                'backend_id': self.backend_id,
                'session_id': session_id,
                'data': request_data
            }
            
            # 发送到连接器
            await self.send_to_backend(forward_msg)
            
            return 202  # Accepted
            
        except Exception as e:
            logger.error(f"[{self.backend_id}] 转发请求失败: {e}")
            raise
    
    def get_status(self) -> dict:
        """获取连接器状态"""
        return {
            'backend_id': self.backend_id,
            'is_active': self.is_active,
            'connected_at': self.connected_at.isoformat(),
            'last_activity': self.last_activity.isoformat(),
            'uptime_seconds': (datetime.now() - self.connected_at).total_seconds(),
            'metadata': self.metadata
        }
    
    async def cleanup(self):
        """清理资源"""
        logger.info(f"[{self.backend_id}] 清理反向连接器")
        self.is_active = False
        
        try:
            if not self.websocket.client_state.DISCONNECTED:
                await self.websocket.close()
        except Exception as e:
            logger.error(f"[{self.backend_id}] 关闭 WebSocket 时出错: {e}")


class ReverseConnectorManager:
    """反向连接器全局管理器"""
    
    def __init__(self):
        self.connectors: Dict[str, ReverseConnector] = {}
        self._lock = asyncio.Lock()
    
    async def register(self, backend_id: str, websocket: WebSocket, metadata: Dict = None) -> ReverseConnector:
        """注册新的反向连接器"""
        async with self._lock:
            # 如果已存在，先清理旧的
            if backend_id in self.connectors:
                logger.warning(f"[{backend_id}] 已存在连接，清理旧连接")
                await self.connectors[backend_id].cleanup()
            
            # 创建新连接器
            connector = ReverseConnector(backend_id, websocket, metadata)
            self.connectors[backend_id] = connector
            
            logger.info(f"[{backend_id}] 反向连接器已注册")
            return connector
    
    async def unregister(self, backend_id: str):
        """注销反向连接器"""
        async with self._lock:
            if backend_id in self.connectors:
                await self.connectors[backend_id].cleanup()
                del self.connectors[backend_id]
                logger.info(f"[{backend_id}] 反向连接器已注销")
    
    def get(self, backend_id: str) -> Optional[ReverseConnector]:
        """获取反向连接器"""
        return self.connectors.get(backend_id)
    
    def exists(self, backend_id: str) -> bool:
        """检查连接器是否存在"""
        return backend_id in self.connectors
    
    def list_all(self) -> Dict[str, dict]:
        """列出所有连接器及其状态"""
        return {
            backend_id: connector.get_status()
            for backend_id, connector in self.connectors.items()
        }
    
    async def cleanup_all(self):
        """清理所有连接器"""
        logger.info("清理所有反向连接器")
        for connector in list(self.connectors.values()):
            await connector.cleanup()
        self.connectors.clear()


# 全局反向连接器管理器实例
reverse_connector_manager = ReverseConnectorManager()
