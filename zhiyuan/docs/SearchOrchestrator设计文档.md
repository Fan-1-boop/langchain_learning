# Search Orchestrator 设计文档

**日期**: 2026-07-10  
**版本**: 1.0  
**作者**: Claude Code

## 1. 概述

Search Orchestrator 是知源项目的下一代联网搜索编排器，基于 LangGraph 工作流框架，集成 Tavily Search、Firecrawl 正文提取、Cohere Rerank、Evidence Checker 和智能引用生成。

### 1.1 目标

- 替换现有的 DDGS 简单搜索，提供更高质量的搜索结果
- 引入证据检查机制，确保答案的事实准确性
- 提供规范的引用格式和来源追溯
- 保持向后兼容，无缝集成到现有 AgenticRagGraph
- 支持普通搜索和深度搜索两种模式

### 1.2 核心特性

- **Tavily 搜索**: 主要搜索引擎，提供高质量结果
- **Firecrawl 正文提取**: 智能清洗网页内容，去除导航、广告等噪音
- **Cohere Rerank**: 语义重排，提升结果相关性
- **Evidence Checker**: 两阶段证据检查（相关性 + 事实核验）
- **引用生成**: 正文编号引用 + 文末详细来源
- **DDGS 降级**: 当 Tavily 失败时自动降级到 DuckDuckGo

---

## 2. 整体架构

```
┌─────────────────────────────────────────────────────────────┐
│                    AnswerOrchestrator                        │
│              (现有的问答编排器，保持兼容)                      │
└────────────────────┬────────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────────┐
│                SearchOrchestrator (新模块)                    │
│  ┌───────────────────────────────────────────────────────┐  │
│  │  LangGraph: SearchState 状态机                         │  │
│  │                                                       │  │
│  │  analyze_query → plan_queries → execute_search        │  │
│  │      ↓                                               │  │
│  │  merge_and_deduplicate → extract_content             │  │
│  │      ↓                                               │  │
│  │  check_relevance (Cohere Rerank + LLM)               │  │
│  │      ↓                                               │  │
│  │  check_evidence → build_citations → return_result   │  │
│  └───────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
         │                           │
         ▼                           ▼
┌──────────────────┐      ┌──────────────────┐
│  Tavily Search   │      │  Firecrawl       │
│  (主要搜索)      │      │  (正文提取)      │
└────────┬─────────┘      └──────────────────┘
         │
         ▼ (降级)
┌──────────────────┐
│  DDGS Search     │
│  (备用搜索)      │
└──────────────────┘
```

---

## 3. 文件结构

```
zhiyuan/
├── search_orchestrator/          # 新模块
│   ├── __init__.py
│   ├── orchestrator.py          # SearchOrchestrator 主类
│   ├── graph.py                 # LangGraph 搜索工作流
│   ├── state.py                 # SearchState 及数据模型
│   ├── nodes.py                 # 图节点实现
│   ├── providers.py             # Tavily/Firecrawl/Cohere 封装
│   ├── evidence_checker.py      # Evidence Checker 实现
│   ├── citation_builder.py      # 引用生成器
│   ├── config.py                # 搜索编排器配置
│   └── utils.py                 # 工具函数
│
├── docs/
│   └── SearchOrchestrator设计文档.md  # 本文档
│
└── qa/
    └── agentic_graph.py         # 适配层：web_search 节点更新
```

---

## 4. 数据模型

### 4.1 Evidence（证据）

```python
@dataclass
class Evidence:
    evidence_id: str
    title: str
    url: str
    raw_content: str
    cleaned_content: str
    relevance_score: float
    relevance_reason: str
    is_relevant: bool
    publisher: str | None = None
    published_date: str | None = None
    supporting_excerpts: list[str] = field(default_factory=list)
    tavily_score: float | None = None
    is_primary_source: bool = False
```

### 4.2 VerifiedClaim（已验证声明）

```python
@dataclass
class VerifiedClaim:
    claim: str
    evidence_ids: list[str]
    verification_status: str  # verified/partially_verified/conflicting/unsupported
    confidence: float
    conflict_description: str | None = None
    is_inference: bool = False
```

**verification_status 说明**:
- `verified`: 至少一个高权威一手来源，或两个相互独立的可靠来源支持
- `partially_verified`: 有相关证据，但证据不完整或只覆盖部分结论
- `conflicting`: 可靠来源之间存在实质冲突
- `unsupported`: 没有证据能够直接支持（此类事实不得作为确定性结论写入答案）

### 4.3 Citation（引用）

```python
@dataclass
class Citation:
    citation_id: int
    evidence_id: str
    title: str
    url: str
    publisher: str | None = None
    published_date: str | None = None
    supporting_excerpt: str | None = None
```

**引用规则**:
- 正文编号顺序按照首次出现顺序生成
- 同一来源重复引用时复用同一编号
- 引用只能来自实际搜索和成功读取的 URL
- 不允许 LLM 自行创建或补全 URL
- `supporting_excerpt` 用于内部核验及调试，默认不完整输出给用户
- 数字、日期、版本、价格、政策条款等信息必须就近引用
- 一个引用必须真正支持其对应的句子
- 同一结论存在多个来源时，可以使用 `[1][2]`

### 4.4 SearchResponse（搜索响应）

```python
@dataclass
class SearchResponse:
    query: str
    references: list[Reference]  # 保持与现有 Reference 兼容
    evidence: list[Evidence]
    verified_claims: list[VerifiedClaim]
    citations: list[Citation]
    missing_information: list[str]
    conflicts: list[str]
    provider_used: str  # "tavily" / "ddgs_fallback"
    fallback_used: bool
    search_rounds: int
    mode: str  # "normal" / "deep"
```

### 4.5 SearchState（图状态）

```python
class SearchState(TypedDict, total=False):
    original_query: str
    search_mode: str
    max_results: int
    extract_content: bool
    generated_queries: list[str]
    raw_results: list[Reference]
    filtered_results: list[Reference]
    evidence: list[Evidence]
    verified_claims: list[VerifiedClaim]
    citations: list[Citation]
    missing_information: list[str]
    conflicts: list[str]
    search_round: int
    errors: list[str]
    fallback_used: bool
```

---

## 5. 配置模型

```python
@dataclass
class SearchOrchestratorConfig:
    # 基础配置
    enabled: bool = True
    default_max_results: int = 6
    default_mode: str = "normal"  # "normal" / "deep"
    
    # Evidence Checker 配置
    evidence_relevance_threshold: float = 0.60
    evidence_min_sources_for_critical_claim: int = 2
    evidence_max_results_to_check: int = 8
    evidence_max_claims_to_verify: int = 10
    evidence_allow_single_primary_source: bool = True
    
    # Firecrawl 配置
    firecrawl_max_chars_per_page: int = 4000
    firecrawl_total_max_chars: int = 8000
    firecrawl_max_pages: int = 2
    
    # 深度搜索配置
    deep_search_max_rounds: int = 2
    deep_search_max_results: int = 10
    
    # 降级配置
    allow_ddgs_fallback: bool = True
    
    # API 密钥（从 config.py 读取）
    tavily_api_key: str = ""
    cohere_api_key: str = ""
    firecrawl_api_key: str = ""
```

---

## 6. LangGraph 工作流节点

### 6.1 analyze_query（分析查询）
- 分析用户查询意图
- 识别关键信息需求
- 判断是否需要多轮搜索

### 6.2 plan_queries（规划查询）
- 生成搜索查询（1-3个变体）
- 确定搜索优先级

### 6.3 execute_search（执行搜索）
- 调用 Tavily Search
- 失败时降级到 DDGS
- 收集原始结果

### 6.4 merge_and_deduplicate（合并去重）
- 合并多轮结果
- 按 URL 去重
- 初步排序（Tavily 分数 + 规则）

### 6.5 extract_content（提取内容）
- 用 Firecrawl 提取正文（Markdown 格式）
- 清洗：删除导航、页脚、广告、重复空行
- 按标题和段落切分
- 根据用户查询计算段落相关性
- 选择最相关段落
- 拼接到 8,000 字符以内

### 6.6 check_relevance（相关性检查）
- Cohere Rerank 重排
- LLM 相关性评分（0-1）
- 过滤低于阈值（0.60）结果
- 标记主要来源

**不只是依赖 Tavily 分数**：最终相关性判断结合标题、snippet 和提取正文。

### 6.7 check_evidence（证据检查）
- 提取关键声明
- 交叉验证事实
- 生成 VerifiedClaim
- 标记冲突和缺失信息

**优先交叉验证的信息类型**:
- 数字和统计数据
- 日期和版本信息
- 政策法规
- 新闻事件
- 产品能力和限制
- 存在争议的结论
- 对用户决策有重要影响的判断

**单一来源例外**: 当存在一个明确、权威的一手来源时，允许单一来源验证。例如：
- 官方 API 文档
- 政府正式文件
- 项目官方 Release

### 6.8 build_citations（构建引用）
- 生成 Citation 列表
- 编号映射
- 准备引用格式

### 6.9 return_result（返回结果）
- 组装 SearchResponse
- 转换为兼容的 Reference 列表

---

## 7. 对外接口

### 7.1 SearchOrchestrator 主类

```python
class SearchOrchestrator:
    def __init__(self, config: SearchOrchestratorConfig | None = None):
        ...
    
    def search(
        self,
        query: str,
        *,
        max_results: int | None = None,
        mode: str = "auto",  # "auto" / "normal" / "deep"
        extract_content: bool | None = None,
    ) -> SearchResponse:
        ...
    
    async def asearch(
        self,
        query: str,
        *,
        max_results: int | None = None,
        mode: str = "auto",
        extract_content: bool | None = None,
    ) -> SearchResponse:
        ...
```

### 7.2 向后兼容适配

保持 `search_web(query, max_results) -> list[Reference]` 继续有效：

```python
# 在 mcp_tools/search_core.py 中
def search_web(query: str, max_results: int = 5) -> list[Reference]:
    """旧接口：内部调用 SearchOrchestrator，保持兼容"""
    orchestrator = get_search_orchestrator()
    response = orchestrator.search(query, max_results=max_results)
    return response.references
```

---

## 8. 环境变量配置

在 `.env` 中添加：

```
# 火山方舟codingplan
api_key=...

# Search Orchestrator
tavily-api=...
cohere-api=...
firecrawl-api=...
```

在 `config.py` 中添加读取：

```python
TAVILY_API_KEY = os.getenv("tavily-api", "")
COHERE_API_KEY = os.getenv("cohere-api", "")
FIRECRAWL_API_KEY = os.getenv("firecrawl-api", "")
```

---

## 9. requirements.txt 更新

```
# 新增依赖
tavily-python>=0.3.0
firecrawl-py>=1.0.0
cohere>=5.0.0
```

---

## 10. 集成到现有 AgenticRagGraph

在 `qa/agentic_graph.py` 中：
- 保持 `web_search` 节点签名不变
- 内部调用 `SearchOrchestrator`
- 使用 `verified_claims`、`citations` 提升回答质量
- 在提示词中告知模型使用引用标记

**引用格式示例**:

```
正文：
Tavily 支持针对新闻查询设置时间范围。[1]

文末来源：
[1] Tavily Search API Reference — Tavily Documentation
    发布机构：Tavily
    日期：2026-xx-xx
    URL：https://...
```

---

## 11. 成本控制策略

Evidence Checker 采用分层实现，控制 LLM 调用成本：

1. Tavily 分数、关键词覆盖、URL 质量等规则完成初筛
2. 仅对前 5 至 8 条候选结果执行语义相关性检查
3. 仅对最终准备使用的关键事实进行交叉验证
4. 普通搜索最多执行一次 Evidence Checker
5. 深度搜索最多执行两轮"证据检查—补充搜索"
6. 已有充分证据后立即停止，不要继续搜索

---

## 12. 降级策略

- 当 Tavily 搜索失败 → 自动降级到 DDGS
- 当 Firecrawl 提取失败 → 使用 Tavily 返回的 snippet
- 当 Cohere Rerank 失败 → 跳过重排，使用原始排序
- 当 Evidence Checker 失败 → 跳过证据检查，返回原始结果

---

## 13. 里程碑

### 里程碑 1：基础搜索集成
- Tavily Search 封装
- DDGS 降级机制
- 基本 SearchOrchestrator 框架

### 里程碑 2：内容提取与重排
- Firecrawl 正文提取与清洗
- Cohere Rerank 集成
- 相关性过滤

### 里程碑 3：Evidence Checker
- 两阶段证据检查实现
- VerifiedClaim 生成
- 冲突检测

### 里程碑 4：引用生成
- Citation 构建
- 引用格式生成
- 集成到回答提示词

### 里程碑 5：完整集成与测试
- 集成到 AgenticRagGraph
- 端到端测试
- 性能调优

---

## 14. 风险与缓解

| 风险 | 影响 | 概率 | 缓解措施 |
|------|------|------|----------|
| API 费用超支 | 高 | 中 | 分层设计，限制 LLM 调用次数 |
| 搜索速度变慢 | 中 | 高 | 异步支持，可选跳过深度检查 |
| 向后兼容性问题 | 高 | 低 | 保持旧接口，通过适配层集成 |
| Cohere/Tavily 服务不可用 | 中 | 低 | DDGS 降级，snippet 备选 |

---

**文档结束**
