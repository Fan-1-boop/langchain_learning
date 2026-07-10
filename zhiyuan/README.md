# 知源（ZhiYuan）· 多源融合多模态知识问答系统

一个把 LangChain 基础链、多模态 RAG、PDF-OCR 摄入、对话记忆、Checkpointer、HITL 人工审批、MCP 工具生态、联网搜索融合进**一个可运行应用**的项目。详见 `docs/项目文档.md`（在 `resume_project/docs/`）。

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
