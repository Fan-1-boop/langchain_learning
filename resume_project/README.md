# LangChain 与 AI Agent 学习项目

这是一个完整的 AI Agent 和 LLM 应用开发学习项目，展示了从基础链到高级 RAG 系统的完整知识体系。

## 📋 项目概览

本项目包含以下核心模块：

| 模块 | 内容 | 状态 |
|------|------|------|
| 01_langchain_basics | LangChain 基础链、提示词模板、输出解析器 | ✅ |
| 02_rag_systems | 从简单关键词检索到完整 PDF OCR RAG 系统 | ✅ |
| 03_langgraph_agents | 记忆管理、Checkpointer、人机交互 HITL | ✅ |
| 04_mcp_servers | MCP 服务器和客户端，工具调用 | ✅ |

---

## 🚀 快速开始

### 环境要求

- Python 3.9+
- pip

### 安装依赖

```bash
pip install langchain langchain-openai langchain-community
pip install langchain-text-splitters chromadb
pip install fastmcp langchain-mcp-adapters
pip install pypdf pypdfium2 rapidocr-onnxruntime
```

### 配置 API Key

在环境变量中设置：

```bash
export deepseek_api_key="your_deepseek_api_key"
export doubao_api_key="your_doubao_api_key"
```

或者使用 `.env` 文件（需要 `python-dotenv`）。

---

## 📁 项目结构

```
resume_project/
├── README.md                          # 项目说明（本文件）
├── 01_langchain_basics/              # LangChain 基础
│   └── 01_simple_chain.py            # 简单链、文本总结、润色
├── 02_rag_systems/                   # RAG 系统
│   ├── 01_simple_rag.py              # 关键词检索 RAG
│   ├── 02_vector_rag.py              # 向量检索 RAG
│   └── 03_pdf_ocr_rag.py             # PDF OCR RAG（完整系统）
├── 03_langgraph_agents/              # LangGraph Agent
│   ├── 01_simple_memory.py           # 简单记忆管理
│   ├── 02_checkpointer_memory.py     # Checkpointer 检查点
│   └── 03_human_in_the_loop.py       # 人机交互 HITL
└── 04_mcp_servers/                   # MCP 服务器
    ├── 01_math_server.py             # 数学工具 MCP
    ├── 02_weather_server.py          # 天气查询 MCP
    └── 03_mcp_client.py              # MCP 客户端
```

---

## 💡 核心功能

### 1. LangChain 基础链

**文件**: `01_langchain_basics/01_simple_chain.py`

功能：
- 使用 LCEL（LangChain Expression Language）构建链
- 文本总结和润色
- PromptTemplate 与 OutputParser

核心代码：
```python
from langchain_core.prompts import PromptTemplate
from langchain_openai import ChatOpenAI
from langchain_core.output_parsers import StrOutputParser

chain = prompt | llm | StrOutputParser()
```

---

### 2. RAG 检索增强生成

#### 2.1 简单关键词 RAG

**文件**: `02_rag_systems/01_simple_rag.py`

功能：
- 文档加载与切分
- 关键词匹配检索
- 基础 RAG 链

#### 2.2 向量检索 RAG

**文件**: `02_rag_systems/02_vector_rag.py`

功能：
- 本地 Embedding（HuggingFace）
- Chroma 向量数据库
- 语义相似度检索

#### 2.3 PDF OCR RAG（完整系统）

**文件**: `02_rag_systems/03_pdf_ocr_rag.py`

**亮点功能**：
- ✅ 混合 OCR 策略（pypdf + RapidOCR）
- ✅ 水印过滤和乱码检测
- ✅ OCR 结果缓存（避免重复处理）
- ✅ 中文友好的文档切分
- ✅ 来源页码标注
- ✅ 内存优化管理

核心流程：
```
PDF → 文本抽取 / OCR → 文档切分 → 向量化 → 向量库 → 检索 → 生成回答
```

---

### 3. LangGraph Agent 与记忆管理

#### 3.1 简单记忆

**文件**: `03_langgraph_agents/01_simple_memory.py`

功能：
- `RunnableWithMessageHistory`
- 会话隔离（session_id）
- 内存历史存储

#### 3.2 Checkpointer 检查点

**文件**: `03_langgraph_agents/02_checkpointer_memory.py`

支持多种 Checkpointer：
| 类型 | 特点 | 适用场景 |
|------|------|----------|
| InMemorySaver | 内存存储，重启丢失 | 测试、开发 |
| SqliteSaver | SQLite 文件持久化 | 日常使用 |
| PostgresSaver | PostgreSQL 数据库 | 生产环境 |
| RedisSaver | 高性能，支持 TTL | 分布式、缓存 |

#### 3.3 人机交互 HITL

**文件**: `03_langgraph_agents/03_human_in_the_loop.py`

功能：
- `interrupt_before` 在工具调用前中断
- `interrupt()` 在工具内部中断
- `Command(resume=...)` 恢复执行
- 人工审批流程

---

### 4. MCP (Model Context Protocol)

#### 4.1 数学 MCP 服务器

**文件**: `04_mcp_servers/01_math_server.py`

提供的工具：
- `add(a, b)` - 加法
- `subtract(a, b)` - 减法
- `multiply(a, b)` - 乘法
- `divide(a, b)` - 除法
- `power(base, exponent)` - 幂运算
- `calculate(expression)` - 表达式计算

传输方式：`stdio`

#### 4.2 天气 MCP 服务器

**文件**: `04_mcp_servers/02_weather_server.py`

提供的工具：
- `get_weather(location)` - 获取天气
- `get_temperature(location)` - 获取温度
- `compare_weather(city1, city2)` - 对比天气
- `list_cities()` - 列出城市

传输方式：`streamable-http` (端口 8000)

#### 4.3 MCP 客户端

**文件**: `04_mcp_servers/03_mcp_client.py`

功能：
- `MultiServerMCPClient` 连接多个 MCP 服务器
- 工具自动注册到 LangChain Agent
- 异步调用支持

---

## 📚 学习路径

### 阶段 1：LangChain 基础
1. 学习 LCEL 管道语法
2. 理解 PromptTemplate 和 OutputParser
3. 练习构建简单的链

### 阶段 2：RAG 系统
1. 从简单关键词检索开始
2. 学习 Embedding 和向量数据库
3. 构建完整的文档问答系统

### 阶段 3：记忆管理
1. 学习会话历史存储
2. 理解 Checkpointer 机制
3. 尝试不同的持久化方案

### 阶段 4：Agent 与工具
1. 学习工具定义和调用
2. 理解 LangGraph 状态机
3. 实现人机交互流程

### 阶段 5：MCP 生态
1. 构建 MCP 服务器
2. 连接多个工具服务
3. 集成到 Agent 中

---

## 🔧 技术栈

| 组件 | 技术 |
|------|------|
| LLM | DeepSeek、豆包（火山方舟）|
| 框架 | LangChain、LangGraph |
| 向量库 | Chroma、InMemoryVectorStore |
| Embedding | HuggingFace、豆包 Embedding |
| OCR | RapidOCR、pypdfium2 |
| 文档处理 | pypdf、PyMuPDF |
| MCP | FastMCP、langchain-mcp-adapters |
| 记忆存储 | SQLite、Redis、PostgreSQL |

---

## 🎯 项目亮点

1. **从简单到复杂**：每个模块都提供从基础到进阶的示例
2. **完整可运行**：所有代码都可以直接运行，有详细注释
3. **中文优化**：专门针对中文文档做了切分和处理优化
4. **工程实践**：包含缓存、内存管理、错误处理等工程细节
5. **模块化设计**：每个模块可以独立使用，也可以组合集成

---

## 📝 使用示例

### 运行简单的 RAG

```bash
cd 02_rag_systems
python 01_simple_rag.py
```

### 运行 PDF OCR RAG

```python
from 03_pdf_ocr_rag import PDFOCRRAG

rag = PDFOCRRAG("your_document.pdf")
rag.build()
rag.chat()  # 进入交互式问答
```

### 使用带记忆的 Agent

```python
from 02_checkpointer_memory import AgentWithMemory

agent = AgentWithMemory(checkpointer_type="sqlite")
response = agent.chat("你好，我叫张三", thread_id="user_1")
```

---

## 📖 相关资源

- [LangChain 官方文档](https://python.langchain.com/)
- [LangGraph 文档](https://langchain-ai.github.io/langgraph/)
- [MCP 规范](https://modelcontextprotocol.io/)
- [DeepSeek API 文档](https://platform.deepseek.com/)

---

## 📄 许可证

MIT License

---

## 🙏 致谢

感谢 LangChain 社区提供的优秀工具和文档。

---

## 📞 联系方式

如有问题或建议，欢迎提 Issue！
