#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MCP Proxy Server - 基于 FastAPI + mcp SDK
提供 SSE 传输的 MCP 协议代理服务
"""

from fastapi import FastAPI, Request, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import StreamingResponse
from sse_starlette.sse import EventSourceResponse
from mcp.types import (
    JSONRPCMessage,
    JSONRPCRequest, 
    JSONRPCResponse,
    JSONRPCNotification,
    JSONRPCError
)
import httpx
import asyncio
import json
import uuid
from typing import Dict, Optional
from datetime import datetime
import logging
try:
    from src.config import settings
    from src.reverse_connector import reverse_connector_manager, ReverseConnector
except ImportError:
    from config import settings
    from reverse_connector import reverse_connector_manager, ReverseConnector

# 使用配置文件中的日志级别
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper()),
    format=settings.log_format
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="MCP Proxy Server",
    description="透明代理 MCP 协议通信",
    version="1.0.0"
)


# ============================================
# 会话管理
# ============================================

class ProxySession:
    """代理会话：管理单个客户端与后端的连接"""
    
    def __init__(self, session_id: str, backend_url: str):
        self.session_id = session_id  # 代理的 session_id
        self.backend_session_id: Optional[str] = None  # 后端的 session_id
        self.backend_url = backend_url
        self.message_queue = asyncio.Queue()
        self.backend_sse_task: Optional[asyncio.Task] = None
        self.http_client = httpx.AsyncClient(timeout=settings.backend_timeout, follow_redirects=True)
        self.created_at = datetime.now()
        self.last_activity = datetime.now()
        
    async def start_backend_listener(self):
        """启动监听后端 SSE 流的任务"""
        if self.backend_sse_task is None:
            self.backend_sse_task = asyncio.create_task(
                self._listen_backend_sse()
            )
    
    async def _listen_backend_sse(self):
        """监听后端 MCP Server 的 SSE 流"""
        try:
            logger.info(f"[{self.session_id}] 连接后端 SSE: {self.backend_url}/sse")
            
            async with self.http_client.stream(
                'GET',
                f'{self.backend_url}/sse',
                headers={'Accept': 'text/event-stream'}
            ) as response:
                logger.info(f"[{self.session_id}] 后端 SSE 已连接，状态码: {response.status_code}")
                
                current_event = None
                async for line in response.aiter_lines():
                    if line.strip():
                        self.last_activity = datetime.now()
                        
                        # 解析 SSE 事件，提取后端 session_id
                        if line.startswith('event:'):
                            current_event = line.split(':', 1)[1].strip()
                        elif line.startswith('data:'):
                            data = line.split('data:', 1)[1].strip()
                            
                            # 如果是 endpoint 事件，提取后端 session_id
                            if current_event == 'endpoint' and 'session_id=' in data:
                                import re
                                match = re.search(r'session_id=([a-f0-9-]+)', data)
                                if match:
                                    self.backend_session_id = match.group(1)
                                    logger.info(f"[{self.session_id}] 获取后端 session_id: {self.backend_session_id}")
                        
                        # 将后端消息放入队列，转发给客户端
                        await self.message_queue.put(line)
                        logger.debug(f"[{self.session_id}] 收到后端消息: {line[:100]}")
                        
        except Exception as e:
            logger.error(f"[{self.session_id}] 后端 SSE 连接错误: {e}")
            # 发送错误给客户端
            error_msg = {
                "jsonrpc": "2.0",
                "error": {
                    "code": -32000,
                    "message": f"Backend connection error: {str(e)}"
                }
            }
            await self.message_queue.put(f"data: {json.dumps(error_msg)}")
    
    async def forward_request(self, request_data: dict) -> int:
        """转发客户端请求到后端"""
        try:
            logger.info(f"[{self.session_id}] 转发请求: {request_data.get('method')} (id: {request_data.get('id')})")
            
            # 验证 JSON-RPC 格式
            try:
                JSONRPCMessage.model_validate(request_data)
            except Exception as e:
                logger.error(f"[{self.session_id}] 无效的 JSON-RPC 消息: {e}")
                raise HTTPException(status_code=400, detail=f"Invalid JSON-RPC message: {str(e)}")
            
            # 等待后端 session_id（如果还没有）
            if not self.backend_session_id:
                # 等待最多 5 秒获取后端 session_id
                for _ in range(50):
                    if self.backend_session_id:
                        break
                    await asyncio.sleep(0.1)
                
                if not self.backend_session_id:
                    logger.warning(f"[{self.session_id}] 未获取到后端 session_id，使用默认路径")
            
            # 构造后端 URL（带后端 session_id）
            if self.backend_session_id:
                backend_messages_url = f'{self.backend_url}/messages/?session_id={self.backend_session_id}'
                logger.info(f"[{self.session_id}] 使用后端 session_id: {self.backend_session_id}")
            else:
                backend_messages_url = f'{self.backend_url}/messages'
            
            # POST 到后端
            response = await self.http_client.post(
                backend_messages_url,
                json=request_data,
                headers={'Content-Type': 'application/json'}
            )
            
            self.last_activity = datetime.now()
            logger.info(f"[{self.session_id}] 后端响应状态: {response.status_code}")
            
            # 如果是重定向，记录最终URL
            if response.history:
                logger.info(f"[{self.session_id}] 经过重定向: {len(response.history)} 次，最终URL: {response.url}")
            
            return response.status_code
            
        except httpx.HTTPError as e:
            logger.error(f"[{self.session_id}] 转发请求失败: {e}")
            raise HTTPException(status_code=502, detail=f"Backend error: {str(e)}")
    
    async def cleanup(self):
        """清理会话资源"""
        logger.info(f"[{self.session_id}] 清理会话")
        
        if self.backend_sse_task:
            self.backend_sse_task.cancel()
            try:
                await self.backend_sse_task
            except asyncio.CancelledError:
                pass
            
        await self.http_client.aclose()


# 全局会话管理器
sessions: Dict[str, ProxySession] = {}

# 反向连接会话类型
class ReverseProxySession:
    """反向连接的代理会话"""
    
    def __init__(self, session_id: str, backend_id: str, reverse_connector: ReverseConnector):
        self.session_id = session_id
        self.backend_id = backend_id
        self.reverse_connector = reverse_connector
        self.message_queue = reverse_connector.message_queue
        self.created_at = datetime.now()
        self.last_activity = datetime.now()
    
    async def forward_request(self, request_data: dict) -> int:
        """转发请求到反向连接器"""
        return await self.reverse_connector.forward_request(self.session_id, request_data)

# 反向连接会话管理
reverse_sessions: Dict[str, ReverseProxySession] = {}


def get_or_create_session(session_id: Optional[str], backend_url: str) -> ProxySession:
    """获取或创建直连会话"""
    if session_id and session_id in sessions:
        logger.info(f"复用现有会话: {session_id}")
        return sessions[session_id]
    
    # 检查会话数量限制
    if len(sessions) >= settings.max_sessions:
        raise HTTPException(
            status_code=503,
            detail=f"Maximum number of sessions ({settings.max_sessions}) reached"
        )
    
    # 检查后端白名单
    if settings.allowed_backends and backend_url not in settings.allowed_backends:
        raise HTTPException(
            status_code=403,
            detail=f"Backend {backend_url} not in allowed list"
        )
    
    # 创建新会话
    new_session_id = session_id or str(uuid.uuid4())
    session = ProxySession(new_session_id, backend_url)
    sessions[new_session_id] = session
    
    logger.info(f"✨ 创建新会话: {new_session_id}, 后端: {backend_url}")
    return session


def get_or_create_reverse_session(session_id: Optional[str], backend_id: str) -> ReverseProxySession:
    """获取或创建反向连接会话"""
    if session_id and session_id in reverse_sessions:
        logger.info(f"复用现有反向连接会话: {session_id}")
        return reverse_sessions[session_id]
    
    # 检查会话数量限制
    total_sessions = len(sessions) + len(reverse_sessions)
    if total_sessions >= settings.max_sessions:
        raise HTTPException(
            status_code=503,
            detail=f"Maximum number of sessions ({settings.max_sessions}) reached"
        )
    
    # 获取反向连接器
    connector = reverse_connector_manager.get(backend_id)
    if not connector:
        raise HTTPException(
            status_code=404,
            detail=f"Backend {backend_id} not found"
        )
    
    # 创建新会话
    new_session_id = session_id or str(uuid.uuid4())
    session = ReverseProxySession(new_session_id, backend_id, connector)
    reverse_sessions[new_session_id] = session
    
    logger.info(f"✨ 创建新反向连接会话: {new_session_id}, backend_id: {backend_id}")
    return session


# ============================================
# API 端点
# ============================================

@app.get("/")
async def root():
    """健康检查和状态"""
    return {
        "service": "MCP Proxy Server",
        "version": "1.0.0",
        "status": "running",
        "active_sessions": len(sessions),
        "endpoints": {
            "sse": "/sse?backend=http://backend:3000",
            "messages": "/messages?session_id=xxx",
            "sessions": "/sessions",
            "cleanup": "/sessions/{session_id} [DELETE]"
        },
        "sessions": [
            {
                "id": sid,
                "backend": session.backend_url,
                "created_at": session.created_at.isoformat(),
                "last_activity": session.last_activity.isoformat()
            }
            for sid, session in sessions.items()
        ]
    }


@app.get("/sessions")
async def list_sessions():
    """列出所有活跃会话"""
    return {
        "direct_sessions": {
            "count": len(sessions),
            "sessions": [
                {
                    "id": sid,
                    "backend": session.backend_url,
                    "created_at": session.created_at.isoformat(),
                    "last_activity": session.last_activity.isoformat(),
                    "active_time": (datetime.now() - session.created_at).total_seconds()
                }
                for sid, session in sessions.items()
            ]
        },
        "reverse_sessions": {
            "count": len(reverse_sessions),
            "sessions": [
                {
                    "id": sid,
                    "backend_id": session.backend_id,
                    "created_at": session.created_at.isoformat(),
                    "last_activity": session.last_activity.isoformat()
                }
                for sid, session in reverse_sessions.items()
            ]
        }
    }


@app.websocket("/ws/connector")
async def connector_websocket(websocket: WebSocket):
    """
    WebSocket 端点：反向连接器注册和通信
    """
    await websocket.accept()
    
    backend_id = None
    connector = None
    
    try:
        # 接收注册消息（包含认证信息）
        register_msg = await websocket.receive_json()
        
        if register_msg.get('type') != 'register':
            await websocket.send_json({
                'type': 'register_error',
                'message': 'First message must be register type'
            })
            await websocket.close()
            return
        
        # 从注册消息中获取认证信息
        backend_id = register_msg.get('backend_id')
        token = register_msg.get('token')
        
        if not backend_id or not token:
            await websocket.send_json({
                'type': 'register_error',
                'message': 'Missing backend_id or token in register message'
            })
            await websocket.close()
            return
        
        # Token 验证
        if not verify_connector_token(token):
            await websocket.send_json({
                'type': 'register_error',
                'message': 'Invalid token'
            })
            await websocket.close()
            return
        
        # 注册连接器
        metadata = register_msg.get('metadata', {})
        connector = await reverse_connector_manager.register(backend_id, websocket, metadata)
        
        logger.info(f"✅ 反向连接器已注册: {backend_id}")
        
        # 发送注册成功响应
        await websocket.send_json({
            'type': 'register_success',
            'backend_id': backend_id,
            'message': 'Successfully registered'
        })
        
        # 启动监听任务
        await connector.listen_to_backend()
        
    except WebSocketDisconnect:
        logger.info(f"[{backend_id}] WebSocket 连接断开")
    except Exception as e:
        logger.error(f"[{backend_id}] WebSocket 错误: {e}")
    finally:
        # 清理
        if backend_id and connector:
            await reverse_connector_manager.unregister(backend_id)


def verify_connector_token(token: str) -> bool:
    """验证连接器 Token"""
    # 从配置获取允许的 tokens
    allowed_tokens = getattr(settings, 'connector_tokens', [])
    
    if not allowed_tokens:
        # 如果没有配置 tokens，允许所有（开发模式）
        logger.warning("未配置 connector_tokens，允许所有连接（不安全）")
        return True
    
    return token in allowed_tokens


@app.get("/connectors")
async def list_connectors():
    """列出所有反向连接器"""
    return {
        "count": len(reverse_connector_manager.connectors),
        "connectors": reverse_connector_manager.list_all()
    }


@app.get("/health")
async def health_check():
    """健康检查端点"""
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "stats": {
            "direct_sessions": len(sessions),
            "reverse_sessions": len(reverse_sessions),
            "reverse_connectors": len(reverse_connector_manager.connectors)
        }
    }


@app.get("/stats")
async def get_stats():
    """获取详细统计信息"""
    return {
        "timestamp": datetime.now().isoformat(),
        "direct_mode": {
            "sessions": len(sessions),
            "sessions_list": [
                {
                    "id": sid,
                    "backend": s.backend_url,
                    "uptime": (datetime.now() - s.created_at).total_seconds()
                }
                for sid, s in sessions.items()
            ]
        },
        "reverse_mode": {
            "connectors": len(reverse_connector_manager.connectors),
            "sessions": len(reverse_sessions),
            "connectors_list": reverse_connector_manager.list_all(),
            "sessions_list": [
                {
                    "id": sid,
                    "backend_id": s.backend_id,
                    "uptime": (datetime.now() - s.created_at).total_seconds()
                }
                for sid, s in reverse_sessions.items()
            ]
        },
        "config": {
            "max_sessions": settings.max_sessions,
            "enable_reverse_connector": settings.enable_reverse_connector,
            "connector_timeout": settings.connector_timeout
        }
    }


@app.get("/sse")
async def sse_endpoint(
    request: Request,
    backend: str = None,  # 后端 MCP Server 地址，默认使用配置文件
    backend_id: str = None,  # 反向连接的 backend_id
    session_id: Optional[str] = None
):
    """
    SSE 端点：客户端通过此端点接收来自后端的消息
    
    参数:
        backend: 后端 MCP Server 的 URL (直连模式)
        backend_id: 反向连接的 backend_id (反向连接模式)
        session_id: 可选的会话ID，用于复用会话
    
    返回:
        SSE 事件流
    """
    
    # 路由逻辑：根据参数选择直连或反向连接模式
    if backend_id:
        # 反向连接模式
        logger.info(f"📡 新的 SSE 连接请求 (反向模式), backend_id={backend_id}, session_id={session_id}")
        
        # 检查连接器是否存在
        if not reverse_connector_manager.exists(backend_id):
            raise HTTPException(
                status_code=404,
                detail=f"Backend {backend_id} not connected. Available: {list(reverse_connector_manager.connectors.keys())}"
            )
        
        # 创建或复用反向连接会话
        session = get_or_create_reverse_session(session_id, backend_id)
    else:
        # 直连模式
        if backend is None:
            backend = settings.default_backend_url
        
        logger.info(f"📡 新的 SSE 连接请求 (直连模式), backend={backend}, session_id={session_id}")
        
        # 获取或创建会话
        session = get_or_create_session(session_id, backend)
    
    # 启动后端监听器（仅直连模式需要）
    if isinstance(session, ProxySession):
        await session.start_backend_listener()
    # 反向连接模式的监听器已在 WebSocket 连接时启动
    
    async def event_generator():
        """生成 SSE 事件流"""
        try:
            # 发送会话信息（MCP 协议需要 endpoint 事件）
            yield {
                "event": "endpoint",
                "data": f"/messages?session_id={session.session_id}"
            }
            
            logger.info(f"[{session.session_id}] SSE 流已建立，开始转发消息")
            
            # 持续从队列读取并转发
            while True:
                # 检查客户端是否断开
                if await request.is_disconnected():
                    logger.info(f"[{session.session_id}] 客户端断开连接")
                    break
                
                try:
                    # 等待消息，带超时（用于发送心跳）
                    message = await asyncio.wait_for(
                        session.message_queue.get(),
                        timeout=settings.heartbeat_interval
                    )
                    
                    # 转发给客户端
                    # 解析 SSE 格式的消息
                    if message.startswith('data:'):
                        data = message.split('data:', 1)[1].strip()
                        yield {"data": data}
                    elif message.startswith('event:'):
                        # 处理命名事件（多行格式）
                        lines = message.split('\n')
                        event_data = {}
                        for line in lines:
                            if line.startswith('event:'):
                                event_data['event'] = line.split(':', 1)[1].strip()
                            elif line.startswith('data:'):
                                event_data['data'] = line.split(':', 1)[1].strip()
                        if event_data:
                            yield event_data
                    else:
                        # 直接转发
                        yield {"data": message}
                        
                except asyncio.TimeoutError:
                    # 发送心跳（注释格式，不会影响客户端）
                    yield {"comment": "heartbeat"}
                    
        except Exception as e:
            logger.error(f"[{session.session_id}] SSE 生成器错误: {e}", exc_info=True)
            yield {
                "event": "error",
                "data": json.dumps({"error": str(e)})
            }
        finally:
            logger.info(f"[{session.session_id}] SSE 连接关闭")
    
    return EventSourceResponse(
        event_generator(),
        headers={
            'Cache-Control': 'no-cache',
            'X-Accel-Buffering': 'no',
            'Connection': 'keep-alive'
        }
    )


@app.post("/messages")
async def messages_endpoint(
    request: Request,
    session_id: str,  # 必需：标识会话
):
    """
    消息端点：接收客户端的 JSON-RPC 请求并转发到后端
    
    参数:
        session_id: 会话ID（从 SSE endpoint 事件中获取）
    
    请求体:
        JSON-RPC 格式的消息
    
    返回:
        202 Accepted（实际响应通过 SSE 返回）
    """
    
    # 检查会话是否存在（支持直连和反向连接两种模式）
    session = None
    if session_id in sessions:
        session = sessions[session_id]
    elif session_id in reverse_sessions:
        session = reverse_sessions[session_id]
    else:
        logger.error(f"会话不存在: {session_id}")
        raise HTTPException(
            status_code=404,
            detail=f"Session {session_id} not found. Connect to /sse first."
        )
    
    # 读取请求体
    try:
        request_data = await request.json()
    except Exception as e:
        logger.error(f"无效的 JSON: {e}")
        raise HTTPException(status_code=400, detail=f"Invalid JSON: {e}")
    
    # 转发到后端
    status_code = await session.forward_request(request_data)
    
    # MCP 协议：POST 请求返回 202 Accepted
    # 实际响应通过 SSE 返回
    return {"status": "accepted"}, status_code if status_code == 202 else 202


@app.delete("/sessions/{session_id}")
async def cleanup_session(session_id: str):
    """手动清理会话"""
    if session_id in sessions:
        session = sessions[session_id]
        await session.cleanup()
        del sessions[session_id]
        logger.info(f"🗑️ 会话已清理: {session_id}")
        return {"status": "cleaned", "session_id": session_id, "type": "direct"}
    elif session_id in reverse_sessions:
        del reverse_sessions[session_id]
        logger.info(f"🗑️ 反向连接会话已清理: {session_id}")
        return {"status": "cleaned", "session_id": session_id, "type": "reverse"}
    
    raise HTTPException(status_code=404, detail="Session not found")


# ============================================
# 生命周期管理
# ============================================

@app.on_event("startup")
async def startup_event():
    logger.info("=" * 60)
    logger.info("🚀 MCP Proxy Server 启动成功")
    logger.info("=" * 60)
    logger.info(f"📡 SSE 端点: /sse?backend=http://backend:port (默认: {settings.default_backend_url})")
    logger.info("📨 消息端点: /messages?session_id=xxx")
    logger.info("📊 状态查看: /")
    logger.info("=" * 60)
    logger.info(f"⚙️  配置来源: .env 文件")
    logger.info(f"🔧 最大会话: {settings.max_sessions}")
    logger.info(f"⏱️  会话超时: {settings.session_timeout}s")
    logger.info(f"🌐 后端超时: {settings.backend_timeout}s")
    if settings.allowed_backends:
        logger.info(f"✅ 后端白名单已启用 ({len(settings.allowed_backends)} 个)")
    logger.info("=" * 60)


@app.on_event("shutdown")
async def shutdown_event():
    logger.info("🛑 MCP Proxy Server 关闭中...")
    
    # 清理所有会话
    for session_id, session in list(sessions.items()):
        await session.cleanup()
    
    sessions.clear()
    logger.info("✅ 所有会话已清理")


def main():
    """主函数"""
    import uvicorn
    import sys
    
    # 命令行参数可以覆盖配置文件
    host = settings.host
    port = settings.port
    
    if len(sys.argv) > 1:
        if sys.argv[1].isdigit():
            port = int(sys.argv[1])
        if len(sys.argv) > 2:
            host = sys.argv[2]
    
    print("\n" + "=" * 60)
    print("🚀 启动 MCP Proxy Server")
    print("=" * 60)
    print(f"📡 监听地址: {host}:{port}")
    print(f"🎯 默认后端: {settings.default_backend_url}")
    print(f"📝 日志级别: {settings.log_level}")
    print(f"⏱️  会话超时: {settings.session_timeout}s")
    print(f"🔒 最大会话: {settings.max_sessions}")
    if settings.allowed_backends:
        print(f"✅ 允许后端: {', '.join(settings.allowed_backends)}")
    else:
        print(f"⚠️  允许后端: 全部（生产环境建议限制）")
    print("=" * 60)
    
    uvicorn.run(
        app,
        host=host,
        port=port,
        log_level=settings.log_level.lower(),
        access_log=True
    )


if __name__ == "__main__":
    main()
