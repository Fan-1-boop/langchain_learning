# 知源（ZhiYuan）· 多源融合多模态知识问答系统

一个把 LangChain 基础链、多模态 RAG、PDF-OCR 摄入、对话记忆、Checkpointer、HITL 人工审批、MCP 工具生态、联网搜索融合进**一个可运行应用**的项目。详见 `docs/项目文档.md`（在 `resume_project/docs/`）。

## 🌐 Web 版本

知源现在有了 Web 界面！详见 [web/README.md](web/README.md)。


### 快速启动 Web 版本

```bash
# 1. 启动后端（终端1）
cd zhiyuan
python web/start-backend.py

# 2. 启动前端（终端2）
cd zhiyuan/web/frontend
npm install
npm run dev
```

然后访问 http://localhost:5173

---

## 🚀 Agentic RAG 问答编排（LangGraph）

知源使用 **LangGraph** 编排一个智能问答流程，核心思想是：**知识库优先，联网兜底，智能判断**。

### 节点编排流程图

```mermaid
%%{ init: { 'theme': 'neutral' } }%%
graph TD
    START([START]) --> classify_input
    
    classify_input{分类输入}
    classify_input -->|闲聊/知识库查询| route_classify{路由分类}
    route_classify -->|end| END([END])
    
    classify_input -->|其他问题| retrieve[检索知识库]
    
    retrieve --> grade_documents{评估文档}
    
    grade_documents -->|有相关内容| generate_kb_answer[生成知识库答案]
    grade_documents -->|可改写| rewrite_question[改写问题]
    grade_documents -->|无相关| web_fallback[联网搜索]
    
    rewrite_question --> retrieve
    
    generate_kb_answer --> END
    web_fallback --> END
    
    style classify_input fill:#ffeaa7
    style retrieve fill:#74b9ff
    style grade_documents fill:#a29bfe
    style generate_kb_answer fill:#55efc4
    style web_fallback fill:#fd79a8
    style rewrite_question fill:#fdcb6e
```

### 详细工作流

```
                    ┌─────────────────────────────────────────────────────────┐
                    │                   知源 Agentic RAG 流程                    │
                    └─────────────────────────────────────────────────────────┘

┌─────────┐
│  START  │
└────┬────┘
     │
     ▼
┌──────────────────────────────────────────────────────────────┐
│         classify_input (分类输入)                        │
│  ┌──────────────────────────────────────────────────┐  │
│  │  判断问题类型：                                  │  │
│  │  • 知识库查询？  → 返回摘要                     │  │
│  │  • 闲聊？        → 直接回复                       │  │
│  │  • 其他？        → 继续检索                     │  │
│  └──────────────────────────────────────────────────┘  │
└──────────────────────┬───────────────────────────────────┘
                       │
           ┌───────────┴───────────┐
           │                       │
       直接回答                 继续检索
           │                       │
           ▼                       ▼
      ┌─────────┐         ┌──────────────────┐
      │   END   │         │   retrieve       │
      └─────────┘         │  (检索知识库)    │
                          └────────┬─────────┘
                                   │
                                   ▼
                          ┌──────────────────┐
                          │ grade_documents  │
                          │  (评估文档)       │
                          └───────┬──────────┘
                                  │
              ┌───────────────────┼───────────────────┐
              │                   │                   │
         有相关内容           可改写(≤1次)        无相关内容
              │                   │                   │
              ▼                   ▼                   ▼
    ┌─────────────────┐ ┌─────────────────┐ ┌─────────────────┐
    │generate_kb_answ│ │ rewrite_question │ │  web_fallback   │
    │  (生成答案)    │ │   (改写问题)     │ │  (联网搜索)     │
    └────────┬────────┘ └────────┬────────┘ └────────┬────────┘
             │                   │                   │
             │                   └─────────┬─────────┘
             │                             │
             │                             │
             └──────────────┬──────────────┘
                            │
                            ▼
                       ┌─────────┐
                       │   END   │
                       └─────────┘
```

### 各节点说明

| 节点 | 职责 | 是否调用 LLM |
|------|------|-------------|
| `classify_input` | 问题分类：识别闲聊/知识库查询/正常问题 | ❌ |
| `retrieve` | 向量检索知识库，获取相关文档片段 | ❌ |
| `grade_documents` | 用 LLM 评估检索结果是否足以回答问题 | ✅ |
| `rewrite_question` | LLM 改写查询词，尝试更好的检索 | ✅ |
| `generate_kb_answer` | 根据知识库片段生成最终答案 | ✅ |
| `web_fallback` | 知识库没命中时，联网搜索并整理答案 | ✅ |

### 四种典型问答路径

#### 路径 1：知识库查询
```
用户："知识库有什么？"
  ↓
classify_input → 识别为知识库查询
  ↓
直接返回知识库摘要（包含文档列表、页数统计）
  ↓
END
```

#### 路径 2：知识库命中
```
用户："什么是 RAG？"
  ↓
classify_input → 正常问题
  ↓
retrieve → 检索到相关片段
  ↓
grade_documents → LLM 评估：可以回答 ✅
  ↓
generate_kb_answer → 根据知识库片段生成答案
  ↓
END
```

#### 路径 3：改写后命中
```
用户："子空间判定"
  ↓
classify_input → 正常问题
  ↓
retrieve → 只找到目录，不够回答
  ↓
grade_documents → LLM 评估：无法回答 ❌
  ↓
rewrite_question → LLM 改写为："线性子空间 判定条件"
  ↓
retrieve → 重新检索
  ↓
grade_documents → LLM 评估：可以回答 ✅
  ↓
generate_kb_answer → 生成答案
  ↓
END
```

#### 路径 4：完全没命中，联网搜索
```
用户："今天有什么新闻？"
  ↓
classify_input → 正常问题
  ↓
retrieve → 没找到相关内容
  ↓
grade_documents → 评估：无法回答 ❌
  ↓
rewrite_question → 改写一次，还是没找到
  ↓
web_fallback → 联网搜索，整理答案 + 参考链接
  ↓
END
```

### 核心代码位置

- **Graph 定义**: [qa/agentic_graph.py](qa/agentic_graph.py)
- **对外门面**: [qa/pipeline.py](qa/pipeline.py)
- **知识库查询工具**: [check_kb.py](check_kb.py)

## 快速开始

```bash
# 1. 装依赖
pip install -r requirements.txt

# 2. 配置密钥
cp .env.example .env
#   填入 api_key

# 3.（可选）启动 MCP 联网搜索服务
# 主程序已内置联网兜底；只有需要给外部 Agent 暴露搜索工具时才启动
python mcp_tools/search_server.py   # 监听 :8000

# 4. 启动主程序
python app.py
```

> 所有命令在 `zhiyuan/` 目录下执行（项目用绝对导入以本目录为根）。

## 目录结构

```
zhiyuan/
├── app.py                # 入口：CLI 多模态交互主循环（含 HITL 审批循环）
├── config.py             # 模型 / Embedding / 路径 集中配置
│
├── ingest/               # 多模态摄入层
│   ├── ocr_pipeline.py   #   扫描 PDF：pypdfium2 渲染页图 + RapidOCR 文本 + 清洗/缓存
│   ├── docling_loader.py #   在线论文：Docling 提取 文+图+表
│   └── text_loader.py    #   本地笔记：TextLoader
│
├── kb/                   # 多模态知识库层
│   ├── embeddings.py     #   doubao-embedding-vision 多模态 Embedding（文 + 图已实现）
│   ├── vectorstore.py    #   Chroma 持久库（文+图同库）
│   ├── image_store.py    #   页面图像落盘 + base64 读取
│   ├── retriever.py      #   多模态混合检索（向量 + 关键词）
│   └── splitter.py       #   中文 RecursiveCharacterTextSplitter
│
├── qa/                   # Agentic RAG 问答编排：KB 优先，联网兜底，候选入库
│   ├── agentic_graph.py  #   LangGraph 状态图：检索、评分、重写、生成、联网兜底
│   ├── pipeline.py       #   AnswerOrchestrator 对外门面
│   └── types.py          #   AnswerResult / Reference / SaveCandidate
│
├── chains/
│   └── rag_chain.py      # 多模态 RAG 链（文本路径已实现，图增强 TODO）
│
├── agent/                # 编排核心
│   ├── main_agent.py     #   create_agent + Checkpointer
│   ├── tools.py          #   进程内工具：RAG 检索 + KB 管理（写操作触发 HITL）
│   └── hitl.py          #   写操作 interrupt / Command(resume) 闸门
│
├── mcp_tools/            # MCP 工具生态（外部能力）
│   ├── search_server.py  #   web_search + deep_research（streamable-http）
│   ├── search_core.py    #   主程序与 MCP 共用的联网搜索核心
│   └── mcp_client.py     #   MultiServerMCPClient 接入
│
├── examples/             # 非核心：MCP server 模板
│   ├── math_server.py
│   └── weather_server.py
│
└── assets/pages/         # 页面图像落盘目录（运行时自动创建）
```

## 实现状态

| 模块 | 状态 | 说明 |
|------|------|------|
| 中文切分 / 图像落盘 / 本地笔记摄入 | ✅ 已实现 | 直接可用 |
| OCR 摄入流水线 | ✅ 已实现 | 移植自 `QA_helper.py`，含水印/乱码清洗与缓存 |
| 文本向量检索 + RAG 链 | ✅ 已实现 | 走 doubao-embedding-vision + DeepSeek |
| Agent + Checkpointer + HITL | ✅ 已实现 | 写操作触发 interrupt，CLI 内审批恢复 |
| Agentic RAG 图编排 | ✅ 已实现 | LangGraph 节点化检索、评分、问题重写、生成 |
| KB 优先 + 联网兜底 | ✅ 已实现 | 知识库重写检索后仍不足时自动联网整理，并附参考链接 |
| 联网结果审批入库 | ✅ 已实现 | 先展示答案，再由用户批准保存整理结果 |
| MCP 联网搜索服务 | ✅ 已实现 | 复用主程序搜索核心；deep_research 为简化版 |
| **图像向量化（多模态入库）** | ✅ 已实现 | 支持本地路径/URL/base64/bytes，兼容 Chroma.add_images |
| **多模态生成路由（切 doubao-seed-2.0-lite）** | ✅ 已实现 | 有图像时自动切 doubao-seed-2.0-lite |
| **KB 摄入/删除与 Chroma 联动** | ✅ 已实现 | 支持 PDF/md/txt/URL 入库，支持按来源删除 |
| 知识图谱接口预留 | ✅ 已实现 | `kb/graph_store.py` 预留 GraphStore/GraphRetriever 概念接口 |

> 带 TODO 的项是骨架留出的生长点，详见 `kb/embeddings.py`、`chains/rag_chain.py`、`agent/tools.py` 内注释。
