# 贡献指南

感谢你考虑为 MCP Proxy 项目做出贡献！

## 如何贡献

### 报告 Bug

如果你发现了 bug，请在 [GitHub Issues](https://github.com/hyx-cn/mcp-proxy/issues) 中创建一个新 issue，包含以下信息：

- Bug 的描述
- 复现步骤
- 期望的行为
- 实际的行为
- 环境信息（操作系统、Python 版本等）
- 相关日志

### 提出新功能

如果你有新功能的想法，也请在 Issues 中讨论。包含：

- 功能描述
- 使用场景
- 可能的实现方案

### 提交代码

1. **Fork 仓库**
   ```bash
   git clone https://github.com/hyx-cn/mcp-proxy.git
   cd mcp-proxy
   ```

2. **创建分支**
   ```bash
   git checkout -b feature/your-feature-name
   ```

3. **进行修改**
   - 遵循项目的代码风格
   - 添加必要的测试
   - 更新相关文档

4. **测试你的更改**
   ```bash
   # 运行测试
   bash tests/test_reverse_connector.sh
   python tests/test_reverse_tools.py
   ```

5. **提交更改**
   ```bash
   git add .
   git commit -m "feat: add your feature description"
   ```

   提交信息格式：
   - `feat: 新功能`
   - `fix: 修复 bug`
   - `docs: 文档更新`
   - `style: 代码格式`
   - `refactor: 重构`
   - `test: 测试相关`
   - `chore: 构建/工具`

6. **推送到 GitHub**
   ```bash
   git push origin feature/your-feature-name
   ```

7. **创建 Pull Request**
   - 在 GitHub 上创建 PR
   - 描述你的更改
   - 链接相关的 issue

## 代码规范

### Python 代码风格

- 遵循 PEP 8
- 使用类型提示
- 添加文档字符串
- 保持函数简洁

示例：

```python
async def process_message(message: Dict[str, Any]) -> Optional[JSONRPCMessage]:
    """
    处理 JSON-RPC 消息
    
    Args:
        message: 原始消息字典
        
    Returns:
        解析后的 JSON-RPC 消息，失败返回 None
        
    Raises:
        ValidationError: 消息格式不正确
    """
    try:
        # 实现逻辑
        pass
    except Exception as e:
        logger.error(f"处理消息失败: {e}")
        return None
```

### 日志规范

- 使用 logger 而不是 print
- 合适的日志级别：
  - DEBUG: 调试信息
  - INFO: 正常操作
  - WARNING: 警告信息
  - ERROR: 错误信息
  - CRITICAL: 严重错误

### 测试规范

- 为新功能添加测试
- 确保测试能够通过
- 测试覆盖边界情况

## 项目结构

```
mcp-proxy/
├── src/                    # 源代码
│   ├── proxy.py           # 代理服务器
│   ├── connector.py       # 连接器
│   ├── reverse_connector.py  # 连接器管理
│   └── config.py          # 配置
├── tests/                 # 测试
├── docs/                  # 文档
├── examples/              # 示例
└── scripts/               # 工具脚本
```

## 开发环境设置

```bash
# 创建虚拟环境
python3 -m venv .venv
source .venv/bin/activate

# 安装依赖
pip install -r requirements.txt

# 运行开发服务器
python -m src.proxy

# 运行测试
bash tests/test_reverse_connector.sh
```

## 发布流程

项目维护者负责发布新版本：

1. 更新版本号（`src/__init__.py`）
2. 更新 CHANGELOG.md
3. 创建 Git tag
4. 发布到 PyPI（如果适用）
5. 创建 GitHub Release

## 获取帮助

- 📚 查看 [文档](docs/)
- 💬 在 [Discussions](https://github.com/hyx-cn/mcp-proxy/discussions) 提问
- 🐛 在 [Issues](https://github.com/hyx-cn/mcp-proxy/issues) 报告问题

## 行为准则

请保持友好和尊重。我们致力于维护一个开放和包容的社区。

---

再次感谢你的贡献！🎉
