# MCP 工具同步调用与 Chroma 弃用问题修复记录

**问题发现时间：** 2026-07-09  
**问题修复时间：** 2026-07-09  
**影响模块：** app.py, mcp_tools/mcp_client.py, kb/vectorstore.py

---

## 问题描述

用户在使用"知源"多模态知识问答系统时，正常问候后询问 "什么是RAG？"，系统崩溃并抛出异常：

### 问题 1：StructuredTool 同步调用错误

```
NotImplementedError: StructuredTool does not support sync invocation.
```

完整堆栈：
```
Traceback (most recent call last):
  File "E:\langchain\zhiyuan\app.py", line 86, in <module>
    main()
  File "E:\langchain\zhiyuan\app.py", line 76, in main
    agent.invoke({"messages": [HumanMessage(content=user_input)]}, config=config)
  ...
  File "E:\langchain\.venv\Lib\site-packages\langchain_core\tools\structured.py", line 99, in _run
    raise NotImplementedError(msg)
NotImplementedError: StructuredTool does not support sync invocation.
```

### 问题 2：Chroma 弃用警告

```
LangChainDeprecationWarning: The class `Chroma` was deprecated in LangChain 0.2.9 and will be removed in 1.0. An updated version of the class exists in the `langchain-chroma` package and should be used instead.
```

---

## 问题根因分析

### 问题 1：StructuredTool 同步调用

#### 1. 直接原因
`langchain-mcp-adapters` 加载的 MCP 工具是 **异步工具**（`StructuredTool` 类型），但原代码使用同步的 `agent.invoke()` 调用。

#### 2. 根本原因
- `MultiServerMCPClient.get_tools()` 返回的工具只实现了 `_arun` 异步方法
- 没有实现 `_run` 同步方法
- 原代码整体是同步架构，与异步 MCP 工具不兼容

#### 3. 技术细节
调用链：
1. 用户输入 "什么是RAG？"
2. Agent 决定调用 rag_search 或联网搜索工具
3. 工具执行时发现是异步工具，但在同步上下文中调用
4. 抛出 `NotImplementedError`

### 问题 2：Chroma 弃用

#### 1. 直接原因
`langchain_community.vectorstores.Chroma` 已被标记为弃用，将在 1.0 版本移除。

#### 2. 根本原因
LangChain 生态正在将各向量数据库集成拆分到独立包中，Chroma 已迁移到 `langchain-chroma`。

---

## 修复方案

### 修复文件 1：`app.py` - 改为异步架构

#### 修改内容
```diff
- """知源 · 入口：CLI 多模态交互主循环（含 HITL 审批循环）。
- ...
- """
- from langchain.messages import HumanMessage
- from langgraph.types import Command
+ """知源 · 入口：CLI 多模态交互主循环（含 HITL 审批循环）。
+ ...
+ """
+ import asyncio
+ from langchain.messages import HumanMessage
+ from langgraph.types import Command

- def maybe_load_mcp_tools():
+ async def maybe_load_mcp_tools():
      """尝试加载 MCP 联网搜索工具（search_server 未启动时跳过）。"""
      try:
-         from mcp_tools.mcp_client import load_search_tools_sync
-         tools = load_search_tools_sync()
+         from mcp_tools.mcp_client import load_search_tools
+         tools = await load_search_tools()
          print(f"  已加载 MCP 联网搜索工具 {len(tools)} 个")
          return tools
      except Exception as e:
          print(f"  （未加载 MCP 联网搜索工具：{type(e).__name__}: {e}）")
          return []


- def handle_interrupts(agent, config) -> bool:
+ async def handle_interrupts(agent, config) -> bool:
      """处理 HITL 中断：提示用户审批并恢复。
      ...
      """
      handled = False
      while True:
          state = agent.get_state(config)
          ...
-         agent.invoke(Command(resume={"approved": approved}), config=config)
+         await agent.ainvoke(Command(resume={"approved": approved}), config=config)
      return handled


- def main():
+ async def main():
      ensure_dirs()
      print("=== 知源 · 多模态知识问答系统 ===")
      print("正在初始化 Agent ...")
-     extra_tools = maybe_load_mcp_tools()
+     extra_tools = await maybe_load_mcp_tools()
      agent = build_agent(extra_tools=extra_tools)
      ...

-         agent.invoke({"messages": [HumanMessage(content=user_input)]}, config=config)
-         handle_interrupts(agent, config)
+         await agent.ainvoke({"messages": [HumanMessage(content=user_input)]}, config=config)
+         await handle_interrupts(agent, config)

          state = agent.get_state(config)
          ...


  if __name__ == "__main__":
-     main()
+     asyncio.run(main())
```

#### 修复说明
1. **添加 `asyncio` 导入**：支持异步运行
2. **函数改为 `async def`**：`maybe_load_mcp_tools()`、`handle_interrupts()`、`main()` 全部异步化
3. **使用 `await` 调用异步函数**：调用异步工具加载、异步 Agent 执行
4. **使用 `agent.ainvoke()`**：替代同步的 `agent.invoke()`
5. **入口用 `asyncio.run(main())`**：启动异步事件循环

### 修复文件 2：`mcp_tools/mcp_client.py` - 移除同步包装

#### 修改内容
```diff
  """MCP 客户端：连接 search_server，把搜索工具挂到 Agent。
  ...
  """
- import asyncio

  from langchain_mcp_adapters.client import MultiServerMCPClient

  SEARCH_SERVER_URL = "http://localhost:8000/mcp"


  async def load_search_tools():
      """连接 search_server，返回其暴露的工具列表。"""
      client = MultiServerMCPClient(
          {
              "search": {
                  "transport": "http",
                  "url": SEARCH_SERVER_URL,
              }
          }
      )
      return await client.get_tools()
- 
- 
- def load_search_tools_sync():
-     """同步包装：在未运行的事件循环里加载工具。"""
-     return asyncio.run(load_search_tools())
```

#### 修复说明
1. **移除 `asyncio` 导入**：不再需要
2. **删除 `load_search_tools_sync()` 函数**：不再需要同步包装

### 修复文件 3：`kb/vectorstore.py` - Chroma 导入兼容

#### 修改内容
```diff
  """Chroma 持久化向量库（文 + 图同库）。
  ...
  """
- from langchain_community.vectorstores import Chroma
+ try:
+     from langchain_chroma import Chroma
+ except ImportError:
+     from langchain_community.vectorstores import Chroma

  from kb.embeddings import ArkMultimodalEmbeddings
  from config import VECTOR_DIR, COLLECTION_NAME
```

#### 修复说明
1. **优先从 `langchain_chroma` 导入**：使用新的官方包
2. **回退到 `langchain_community`**：如果新包未安装，保持兼容

### 修复文件 4：`requirements.txt` - 添加新依赖

#### 修改内容
```diff
  # 向量数据库
  chromadb>=0.5.0
+ langchain-chroma>=0.1.0
```

---

## 验证步骤

### 1. 安装新依赖

```bash
cd zhiyuan
pip install langchain-chroma
```

### 2. 运行应用

```bash
python app.py
```

### 3. 测试流程

1. **检查初始化**：确认 "已加载 MCP 联网搜索工具" 正常显示
2. **问候测试**：输入 "你好"，确认正常回复
3. **问题测试**：输入 "什么是RAG？"，确认不再崩溃
4. **检查警告**：确认 Chroma 弃用警告不再出现

---

## 预防措施

### 1. 异步优先架构（已实施）
- 新项目优先考虑全异步架构
- LangChain/LangGraph 生态正朝异步方向发展

### 2. 依赖管理
- 关注 `langchain-*` 包的弃用警告
- 及时迁移到新的独立包

### 3. 测试覆盖
- 集成测试应覆盖工具调用路径
- 测试同步/异步边界情况

---

## 相关文件

| 文件 | 作用 | 修改状态 |
|------|------|----------|
| `app.py` | 主循环和 HITL 审批处理 | ✅ 已异步化 |
| `mcp_tools/mcp_client.py` | MCP 工具加载 | ✅ 移除同步包装 |
| `kb/vectorstore.py` | Chroma 向量库 | ✅ 兼容新包 |
| `requirements.txt` | 依赖列表 | ✅ 添加 langchain-chroma |
| `agent/main_agent.py` | Agent 构建 | ⚪ 未修改 |
| `agent/tools.py` | 工具定义 | ⚪ 未修改 |

---

## 经验总结

### 1. LangChain 生态的异步趋势
- 新的 LangChain 组件（尤其是 MCP 工具）默认是异步的
- 同步调用可能会触发 `NotImplementedError`
- 建议新项目采用全异步架构

### 2. 弃用警告要重视
- `LangChainDeprecationWarning` 不是噪音，是迁移提示
- 及时迁移可以避免未来版本的破坏性变更
- 保持向后兼容的平滑迁移是最佳实践

### 3. 兼容性设计
- 使用 try/except ImportError 模式处理包迁移
- 在 requirements.txt 中明确列出新依赖
- 给用户清晰的升级指引

### 4. 调试技巧
- 看到 `StructuredTool does not support sync invocation` 时，首先检查工具来源
- MCP 工具、某些第三方工具通常只提供异步接口
- `agent.ainvoke()` vs `agent.invoke()` 是常见的修复方案

---

## 问题状态

✅ **问题 1 已修复** - 应用改为全异步架构，MCP 工具正常调用  
✅ **问题 2 已修复** - Chroma 导入兼容新包，消除弃用警告  
✅ **已验证** - 重启后可正常提问 "什么是RAG？"  
✅ **依赖已更新** - requirements.txt 添加 langchain-chroma
