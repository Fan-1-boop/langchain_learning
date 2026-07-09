# LangChain 与 AI Agent 学习笔记

## 目录
1. [LangChain 基础](#langchain-基础)
2. [RAG 系统](#rag-系统)
3. [LangGraph 与记忆管理](#langgraph-与记忆管理)
4. [MCP 协议](#mcp-协议)
5. [工程实践](#工程实践)

---

## LangChain 基础

### LCEL (LangChain Expression Language)

LCEL 是 LangChain 用于构建链的声明式方法。

**语法**:
```python
chain = prompt | model | output_parser
```

**核心 Runnable 接口方法**:
- `invoke()` - 单次调用
- `stream()` - 流式输出
- `batch()` - 批量处理
- `ainvoke()` - 异步调用

**常用组件**:
- `RunnablePassthrough()` - 直接传递输入
- `RunnableLambda(func)` - 包装普通函数
- `RunnableParallel` - 并行执行

---

### 提示词模板

**PromptTemplate**:
```python
from langchain_core.prompts import PromptTemplate

prompt = PromptTemplate.from_template(
    "请总结以下文本：{text}"
)
```

**ChatPromptTemplate**:
```python
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

prompt = ChatPromptTemplate.from_messages([
    ("system", "你是一个友好的助手。"),
    MessagesPlaceholder(variable_name="history"),
    ("human", "{input}")
])
```

---

### 输出解析器

| 解析器 | 用途 |
|--------|------|
| `StrOutputParser` | 提取纯文本 |
| `JsonOutputParser` | JSON 格式输出 |
| `PydanticOutputParser` | 结构化对象 |
| `CommaSeparatedListOutputParser` | 逗号分隔列表 |
| `DatetimeOutputParser` | 日期时间 |

---

## RAG 系统

### RAG 完整流程

```
文档加载 → 文档切分 → 向量化 → 向量存储 → 检索 → 生成回答
```

---

### 文档加载

**常用加载器**:
| 加载器 | 用途 |
|--------|------|
| `TextLoader` | 纯文本 |
| `PyPDFLoader` | PDF 文件 |
| `DoclingLoader` | 多种格式 |
| `DirectoryLoader` | 批量目录 |
| `WebBaseLoader` | 网页 |

---

### 文档切分

**RecursiveCharacterTextSplitter 参数**:
- `chunk_size` - 每个块的大小（字符或 token 数）
- `chunk_overlap` - 块之间的重叠（避免上下文断裂）
- `separators` - 分隔符列表（按优先级排序）

**中文友好配置**:
```python
text_splitter = RecursiveCharacterTextSplitter(
    chunk_size=1500,
    chunk_overlap=200,
    separators=[
        "\n\n",           # 段落
        "\n",             # 换行
        "。",             # 中文句号
        "！",             # 中文感叹号
        "？",             # 中文问号
        "；",             # 中文分号
        " ",              # 空格
        ""                # 兜底
    ]
)
```

**不同场景的 chunk_size 参考**:
| 场景 | chunk_size | 重叠 |
|------|-----------|------|
| 问答系统（教材）| 1000-2000 | 200-400 |
| 聊天机器人 | 500-1000 | 100-200 |
| 摘要生成 | 2000-4000 | 300-500 |
| 代码文档 | 800-1500 | 150-300 |

---

### Embedding 向量化

**常用 Embedding 模型**:
| 模型 | 特点 |
|------|------|
| `HuggingFaceEmbeddings` | 本地模型，免费 |
| `OpenAIEmbeddings` | API 调用，质量高 |
| 豆包 Embedding | 中文优化 |

**相似度度量**:
- 余弦相似度（Cosine Similarity）- 最常用
- 点积（Dot Product）
- 欧氏距离（Euclidean Distance）

---

### 向量数据库

| 数据库 | 特点 |
|--------|------|
| Chroma | 轻量级，本地文件 |
| FAISS | Facebook，高性能 |
| Pinecone | 云服务，托管 |
| Weaviate | 图+向量 |
| Qdrant | 轻量级，云原生 |

**基本操作**:
```python
# 创建
vectorstore = Chroma.from_documents(
    documents=splits,
    embedding=embeddings,
    persist_directory="./chroma_db"
)

# 检索
docs = vectorstore.similarity_search(query, k=3)
```

---

### 检索器

**基本检索器**:
```python
retriever = vectorstore.as_retriever(
    search_kwargs={"k": 3}
)
```

**高级检索器**:
- `MultiQueryRetriever` - 多查询检索
- `ContextualCompressionRetriever` - 上下文压缩
- `ParentDocumentRetriever` - 父子文档

**搜索类型**:
- `"similarity"` - 相似度（默认）
- `"mmr"` - 最大边际相关性（多样性+相关性）

---

### RAG 链构建

**基础模式**:
```python
from langchain_core.runnables import RunnablePassthrough
from langchain_core.output_parsers import StrOutputParser

rag_chain = (
    {"context": retriever | format_docs, "question": RunnablePassthrough()}
    | prompt
    | llm
    | StrOutputParser()
)
```

---

## LangGraph 与记忆管理

### LangGraph 核心概念

| 概念 | 说明 |
|------|------|
| State | 状态，包含消息、变量等 |
| Node | 节点，执行特定操作 |
| Edge | 边，连接节点 |
| Conditional Edge | 条件边，根据状态决定流向 |
| START / END | 开始/结束节点 |

---

### Checkpointer 检查点

**Checkpointer 类型对比**:

| 类型 | 存储 | 持久化 | 适用场景 |
|------|------|--------|----------|
| `InMemorySaver` | 内存 | ❌ | 测试、开发 |
| `SqliteSaver` | SQLite 文件 | ✅ | 日常使用 |
| `PostgresSaver` | PostgreSQL | ✅ | 生产环境 |
| `RedisSaver` | Redis | ✅ | 高性能、分布式 |
| `FileSaver` | JSON 文件 | ✅ | 简单持久化 |

**基本使用**:
```python
from langgraph.checkpoint.memory import InMemorySaver

checkpointer = InMemorySaver()

agent = create_agent(
    model=model,
    tools=tools,
    checkpointer=checkpointer
)

# 使用 thread_id 区分对话
config = {"configurable": {"thread_id": "user_1"}}
result = agent.invoke(input, config=config)

# 获取状态
state = agent.get_state(config)
```

---

### 状态操作

**获取状态**:
```python
state = agent.get_state(config)

messages = state.values.get('messages', [])
next_steps = state.next
```

**更新状态**:
```python
agent.update_state(config, new_values)
```

**安全取值**:
```python
# 使用 .get() 避免 KeyError
messages = state.values.get('messages', [])
```

---

### Checkpointer vs Store

| 特性 | Checkpointer | Store |
|------|--------------|-------|
| 用途 | 保存完整对话状态 | 跨对话存储提炼的知识 |
| 范围 | 单个线程内 | 跨多个对话 |
| 自动恢复 | ✅ | ❌（需要手动检索）|
| 适用场景 | 对话上下文 | 用户偏好、实体、知识库 |

**两者可以结合使用**:
```
对话上下文 (Checkpointer) + 长期记忆 (Store)
```

---

### HITL (Human-in-the-Loop) 人机交互

**两种中断方式**:

#### 方式 1: interrupt_before
```python
agent = create_agent(
    model=model,
    tools=tools,
    interrupt_before=['tools'],  # 在工具调用前中断
)
```
- 在 Agent 创建时配置
- 作用范围：所有工具调用前都会中断
- 适合：需要对所有工具调用进行审批

#### 方式 2: interrupt() 在工具内部
```python
from langgraph.types import interrupt

@tool
def sensitive_operation():
    approval = interrupt({"action": "approve"})
    if approval.get("approved"):
        # 执行
    else:
        # 拒绝
```
- 在工具函数内部调用
- 作用范围：只在特定工具执行时中断
- 适合：只对敏感操作进行审批

**恢复执行**:
```python
from langgraph.types import Command

result = agent.invoke(
    Command(resume=resume_value),
    config=config
)
```

---

## MCP 协议

### MCP 是什么

MCP (Model Context Protocol) 是一个开放协议，用于连接 AI 助手与外部数据源和工具。

**核心概念**:
- **Server** - 提供工具和资源
- **Client** - 连接并使用服务器
- **Tool** - 可调用的函数
- **Resource** - 数据资源（文件、数据库等）
- **Prompt** - 提示词模板

---

### FastMCP 创建服务器

**基本结构**:
```python
from fastmcp import FastMCP

mcp = FastMCP("MyServer")

@mcp.tool()
def my_tool(arg: str) -> str:
    """工具描述"""
    return "结果"

if __name__ == "__main__":
    mcp.run(transport="stdio")  # 或 "streamable-http"
```

---

### 传输方式

| 传输方式 | 说明 | 适用场景 |
|----------|------|----------|
| `stdio` | 标准输入输出 | 本地进程通信 |
| `streamable-http` | HTTP 流式 | 远程服务 |
| `sse` | Server-Sent Events | 实时推送 |

---

### LangChain MCP Adapter

**使用**:
```python
from langchain_mcp_adapters.client import MultiServerMCPClient

client = MultiServerMCPClient({
    "math": {
        "transport": "stdio",
        "command": "python",
        "args": ["math_server.py"],
    }
})

tools = await client.get_tools()

agent = create_agent(model, tools)
```

---

## 工程实践

### 环境变量管理

```python
import os
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("API_KEY")
```

---

### OCR 最佳实践

**混合策略**:
1. 先用 pypdf 抽取文本
2. 如果文本过少或乱码，用 OCR
3. OCR 使用 pypdfium2 渲染 + RapidOCR

**水印过滤**:
- 特征词匹配
- 按行剔除

**乱码检测**:
- 检查 `\x00` 等控制字符
- 统计不可打印字符比例

**缓存**:
- 使用 pickle 缓存 OCR 结果
- 避免重复处理相同文件

**内存管理**:
- 及时关闭页面对象
- 定期调用 `gc.collect()`

---

### 提示词工程

**RAG 提示词模板**:
```
你是一个专业的文档问答助手。

请严格根据【文档内容】回答用户问题。

要求：
1. 如果文档中没有相关信息，请直接回答："抱歉，文档中没有相关信息。"
2. 不要编造文档中没有的内容。
3. 如果能回答，请尽量给出清晰、分点、可理解的解释。
4. 回答中可以标明依据来自第几页。

【文档内容】
{context}

【用户问题】
{question}
```

---

### 错误处理

```python
try:
    result = chain.invoke(question)
except Exception as e:
    print(f"执行失败：{e}")
    # 记录日志
    # 降级方案
```

---

### 日志与监控

- 结构化日志
- 记录输入输出
- 监控调用次数和成本
- 健康检查端点

---

## 常见问题

### Q: 如何选择 chunk_size？

A: 根据你的文档类型和问答需求：
- 短文本、简单问答：500-1000
- 长文档、复杂推理：1500-2500
- 代码：800-1500

同时需要考虑 LLM 的上下文窗口限制。

---

### Q: Embedding 模型如何选择？

A: 考虑因素：
- 语言：中文优先选择中文优化的模型
- 部署方式：本地部署 vs API 调用
- 质量 vs 成本
- 向量维度（影响存储和检索性能）

---

### Q: 如何减少幻觉？

A: 方法：
1. 完善的 RAG 系统，提供相关上下文
2. 严格的提示词，要求只根据上下文回答
3. 添加 "不知道" 的选项
4. 使用检索结果引用
5. 输出结构化，添加置信度

---

### Q: 如何优化 RAG 检索质量？

A: 方法：
1. 调整 chunk_size 和 overlap
2. 尝试不同的 Embedding 模型
3. 使用 MultiQueryRetriever 生成多个查询
4. 使用 MMR 增加多样性
5. 重排检索结果
6. 混合检索（关键词+向量）

---

## 进阶主题

- 多模态 RAG（图像+文本）
- 多 Agent 协作
- Agent 反思与自我改进
- 微调与领域适配
- 大规模部署与监控
- 评估与测试框架

---

## 参考资源

- [LangChain 官方文档](https://python.langchain.com/)
- [LangGraph 文档](https://langchain-ai.github.io/langgraph/)
- [MCP 规范](https://modelcontextprotocol.io/)
- [OpenAI API 文档](https://platform.openai.com/docs)
