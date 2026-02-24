#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MCP Proxy Server 配置文件
"""

from pydantic_settings import BaseSettings
from pydantic import field_validator
from typing import List, Optional


class Settings(BaseSettings):
    """代理服务器配置"""
    
    # ============================================
    # 服务器配置
    # ============================================
    host: str = "0.0.0.0"
    port: int = 9901
    
    # ============================================
    # 后端服务器配置
    # ============================================
    default_backend_url: str = "http://127.0.0.1:9012"
    
    # 允许的后端服务器列表（安全考虑，留空表示允许所有）
    allowed_backends: List[str] = []
    
    @field_validator('allowed_backends', mode='before')
    @classmethod
    def parse_allowed_backends(cls, v):
        """处理 allowed_backends 的不同输入格式"""
        if isinstance(v, str):
            # 如果是空字符串，返回空列表
            if not v.strip():
                return []
            # 如果是逗号分隔的字符串，拆分成列表
            return [x.strip() for x in v.split(',') if x.strip()]
        return v if isinstance(v, list) else []
    
    # 示例配置：
    # allowed_backends: List[str] = [
    #     "http://localhost:3000",
    #     "http://localhost:3001",
    #     "https://mcp.example.com",
    # ]
    
    # ============================================
    # 会话配置
    # ============================================
    # 会话超时时间（秒）
    session_timeout: int = 3600
    
    # 最大会话数
    max_sessions: int = 100
    
    # 自动清理过期会话的间隔（秒）
    cleanup_interval: int = 300
    
    # ============================================
    # 网络配置
    # ============================================
    # 后端连接超时（秒）
    backend_timeout: int = 30
    
    # SSE 心跳间隔（秒）
    heartbeat_interval: int = 30
    
    # ============================================
    # 日志配置
    # ============================================
    log_level: str = "INFO"
    log_format: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    
    # ============================================
    # 安全配置
    # ============================================
    # 是否需要认证
    require_auth: bool = False
    
    # API Key（如果需要）
    api_key: Optional[str] = None
    
    # CORS 配置
    enable_cors: bool = True
    cors_origins: List[str] = ["*"]
    
    @field_validator('cors_origins', mode='before')
    @classmethod
    def parse_cors_origins(cls, v):
        """处理 cors_origins 的不同输入格式"""
        if isinstance(v, str):
            if not v.strip() or v == "*":
                return ["*"]
            return [x.strip() for x in v.split(',') if x.strip()]
        return v if isinstance(v, list) else ["*"]
    
    # ============================================
    # 反向连接配置
    # ============================================
    # 是否启用反向连接器
    enable_reverse_connector: bool = True
    
    # 允许的连接器 tokens
    connector_tokens: List[str] = []
    
    @field_validator('connector_tokens', mode='before')
    @classmethod
    def parse_connector_tokens(cls, v):
        """处理 connector_tokens 的不同输入格式"""
        if isinstance(v, str):
            if not v.strip():
                return []
            return [x.strip() for x in v.split(',') if x.strip()]
        return v if isinstance(v, list) else []
    
    # 连接器超时时间（秒）
    connector_timeout: int = 300
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


# 全局配置实例
settings = Settings()


# ============================================
# 配置验证函数
# ============================================

def validate_backend_url(backend_url: str) -> bool:
    """验证后端 URL 是否在允许列表中"""
    if not settings.allowed_backends:
        # 如果列表为空，允许所有
        return True
    
    return backend_url in settings.allowed_backends


def get_config_info() -> dict:
    """获取配置信息（用于调试和状态查看）"""
    return {
        "server": {
            "host": settings.host,
            "port": settings.port,
        },
        "backend": {
            "default_url": settings.default_backend_url,
            "allowed_backends": settings.allowed_backends if settings.allowed_backends else "all",
            "timeout": settings.backend_timeout,
        },
        "session": {
            "max_sessions": settings.max_sessions,
            "timeout": settings.session_timeout,
            "cleanup_interval": settings.cleanup_interval,
        },
        "security": {
            "require_auth": settings.require_auth,
            "cors_enabled": settings.enable_cors,
        },
        "logging": {
            "level": settings.log_level,
        }
    }


if __name__ == "__main__":
    import json
    print("当前配置:")
    print(json.dumps(get_config_info(), indent=2, ensure_ascii=False))
