# 更新日志

所有重要的项目更改都将记录在此文件中。

格式基于 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.0.0/)，
版本号遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

## [1.0.0] - 2026-02-15

### 新增

- ✨ 实现 MCP 代理服务器，支持透明代理 MCP 协议
- ✨ 支持直连模式（Direct Mode）
- ✨ 支持反向连接模式（Reverse Connection Mode）
- ✨ WebSocket 反向连接通道
- ✨ Token 认证机制
- ✨ 会话管理和自动清理
- ✨ SSE 流式传输支持
- ✨ 后端白名单功能
- ✨ 健康检查和监控 API
- ✨ 详细的连接状态统计
- 📝 完整的项目文档
- 🐳 Docker 和 Docker Compose 支持
- 🔧 配置文件管理
- 🧪 测试脚本和示例

### 特性

#### 代理服务器
- FastAPI 异步架构
- 支持 SSE 和 WebSocket
- 多后端路由
- 会话隔离
- 超时自动清理
- 详细日志追踪

#### 反向连接器
- 主动连接到代理服务器
- 自动重连机制
- 心跳保活
- 多会话管理
- 本地 MCP Server 通信
- 详细的消息日志

#### 监控和管理
- `/health` - 健康检查
- `/connectors` - 连接器列表
- `/sessions` - 会话列表
- `/stats` - 详细统计

### 文档

- README.md - 项目主文档
- CONNECTOR_README.md - 连接器详细文档
- DEPLOYMENT.md - 部署指南
- ARCHITECTURE.md - 架构设计
- CONFIG_GUIDE.md - 配置指南
- PROJECT_STRUCTURE.md - 项目结构
- CONTRIBUTING.md - 贡献指南

---

## [未发布]

### 计划新增

- [ ] Prometheus metrics 支持
- [ ] 请求限流
- [ ] 访问日志
- [ ] 管理 Web UI
- [ ] 连接器集群模式
- [ ] 负载均衡
- [ ] 失败重试策略

### 计划改进

- [ ] 更好的错误处理
- [ ] 性能优化
- [ ] 更多测试用例
- [ ] API 文档（OpenAPI）

---

[1.0.0]: https://github.com/hyx-cn/mcp-proxy/releases/tag/v1.0.0
