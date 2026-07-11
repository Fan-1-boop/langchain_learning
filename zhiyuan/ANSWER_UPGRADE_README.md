# 知源答案生成与展示升级说明

## 概述

本次升级为知源项目添加了更结构化的答案生成能力和 Markdown 渲染支持，包括：

1. **AnswerPlan 数据模型** - 定义答案结构
2. **AnswerPlanner** - 智能规划答案内容和结构
3. **AnswerGenerator** - 基于规划生成完整答案
4. **前端 Markdown 渲染器** - 安全美观地展示 Markdown 答案

## 文件结构

### 新增文件

```
zhiyuan/
├── qa/
│   ├── answer_generator.py      # 答案规划与生成核心模块
│   └── response_models.py       # 增强的响应数据模型
├── web/frontend/src/
│   └── components/
│       └── MarkdownRenderer.tsx # Markdown 渲染组件
└── ANSWER_UPGRADE_README.md     # 本文档
```

### 修改文件

```
zhiyuan/
├── qa/
│   ├── __init__.py              # 更新导出
│   └── agentic_graph.py         # 已保留原始版本
└── web/frontend/src/components/
    └── MessageBubble.tsx        # 更新支持 Markdown 渲染
```

## 核心功能说明

### 1. AnswerPlan - 答案规划数据模型

```python
from qa.answer_generator import AnswerPlan, AnswerIntent, AnswerDepth

# 创建答案规划
plan = AnswerPlan(
    intent=AnswerIntent.CONCEPT_EXPLANATION,
    depth=AnswerDepth.STANDARD,
    sections=["定义", "通俗理解", "工作原理", "应用示例"],
    need_definition=True,
    need_example=True,
)
```

**支持的意图类型：**
- `SIMPLE_FACT` - 简单事实
- `CONCEPT_EXPLANATION` - 概念解释（默认）
- `HOW_TO` - 操作指南
- `COMPARISON` - 对比分析
- `TROUBLESHOOTING` - 故障排查
- `RESEARCH_ANALYSIS` - 研究分析
- `CODE_GENERATION` - 代码生成
- `SUMMARIZATION` - 总结
- `RECOMMENDATION` - 推荐
- `GENERAL` - 通用

**支持的深度：**
- `BRIEF` - 简洁回答
- `STANDARD` - 标准回答（默认）
- `DEEP` - 深度回答

### 2. AnswerPlanner - 答案规划器

```python
from qa.answer_generator import AnswerPlanner

# 创建规划器（需要 LLM 实例）
planner = AnswerPlanner(llm=my_llm_instance)

# 规划答案
plan = planner.plan(
    "什么是 RAG？",
    has_rag_context=True,
    has_search_results=False,
)

# 或使用启发式规则（不需要 LLM）
plan = AnswerPlan.fallback_for_question("什么是 RAG？")
```

### 3. AnswerGenerator - 答案生成器

```python
from qa.answer_generator import AnswerGenerator

# 创建生成器
generator = AnswerGenerator(llm=my_llm_instance)

# 生成答案
answer = generator.generate(
    question="什么是 RAG？",
    plan=plan,
    rag_context=kb_context,      # 可选
    references=search_refs,      # 可选
    verified_claims=claims,      # 可选
)
```

### 4. 响应数据模型

```python
from qa.response_models import (
    AnswerResponse,
    AnswerMetadata,
    CitationResponse,
    AnswerFormat,
    AnswerType,
)

# 创建响应
response = AnswerResponse(
    type=AnswerType.ANSWER,
    format=AnswerFormat.MARKDOWN,
    answer="## 什么是 RAG\n\n...",
    citations=[CitationResponse(id=1, title="...", url="...")],
    metadata=AnswerMetadata(
        intent="concept_explanation",
        depth="standard",
        used_rag=True,
        answer_source="knowledge_base",
    )
)

# 简单响应
simple_response = AnswerResponse.create_simple(
    "这是答案",
    answer_source="knowledge_base",
    format=AnswerFormat.MARKDOWN,
)
```

## 前端使用

### MarkdownRenderer 组件

```tsx
import { MarkdownRenderer } from '@/components/MarkdownRenderer';

<MarkdownRenderer
  content="## 标题\n\n这是一段 **Markdown** 文本"
  className="custom-class"
/>
```

**支持的 Markdown 特性：**
- 标题 (h1-h6)
- 列表（有序/无序）
- 表格
- 代码块（带语言高亮和复制按钮）
- 行内代码
- 链接
- 引用块
- 粗体/斜体
- 分隔线

**安全特性：**
- 使用 `rehype-sanitize` 过滤 HTML
- 外部链接添加 `rel="noopener noreferrer nofollow"`
- 禁止危险标签和属性

## 与现有系统集成

由于循环依赖问题，本次升级采用了 **增量集成** 策略：

1. **保留现有 agentic_graph.py** - 确保现有功能正常工作
2. **新增独立模块** - answer_generator.py 和 response_models.py
3. **前端升级完成** - Markdown 渲染器已就绪

### 如何集成到现有系统（可选）

如果需要在现有问答流程中使用新功能，建议按以下步骤操作：

1. 在 `pipeline.py` 中选择性导入新模块
2. 在调用 LLM 生成答案时，先使用 AnswerPlanner 规划
3. 使用 AnswerGenerator 生成完整的 Markdown 答案
4. 通过 AnswerResponse 包装结果

或者更简单的方式：

- 仅更新提示词（Prompt）来引导 LLM 生成更结构化的 Markdown 答案
- 利用已就绪的前端 Markdown 渲染器来展示

### 更新提示词示例

可以修改 `WEB_ANSWER_PROMPT` 和 `KB_ANSWER_PROMPT` 来引导更结构化的输出：

```python
KB_ANSWER_PROMPT = """你是「知源」的知识库问答模块。请只根据【知识库片段】回答【用户问题】。

要求：
1. 使用 Markdown 格式
2. 用 ## 标题组织内容
3. 分点说明（1. 2. 3.）
4. 关键术语加粗
5. 代码使用代码块

【知识库片段】
{context}

【用户问题】
{question}

请给出回答：
"""
```

## 前端依赖安装

项目需要安装以下依赖来支持 Markdown 渲染：

```bash
cd zhiyuan/web/frontend
npm install
```

主要新增的依赖：
- `react-markdown` - Markdown 解析
- `remark-gfm` - GitHub Flavored Markdown 支持
- `rehype-sanitize` - HTML 安全过滤

## 测试验证

### AnswerPlanner 测试

```bash
cd zhiyuan
# 运行简单的测试脚本（需要配置 LLM）
python -c "
from qa.answer_generator import AnswerPlan
plan = AnswerPlan.fallback_for_question('什么是 RAG？')
print(f'意图: {plan.intent}')
print(f'章节: {plan.sections}')
"
```

### 前端测试

```bash
cd zhiyuan/web/frontend
npm run dev
```

在聊天界面测试：
1. 输入包含 Markdown 的测试内容
2. 验证标题、列表、代码块的渲染效果
3. 验证安全过滤是否生效

## 迁移指南

### 从简单文本迁移到 Markdown 答案

1. 更新提示词引导 LLM 生成 Markdown（见上文）
2. 前端已支持 Markdown 渲染，无需修改
3. MessageBubble 会自动检测并渲染 Markdown 内容

### 检测 Markdown 内容

MessageBubble 使用简单规则检测 Markdown：
- 以 `##` 或 `###` 开头
- 包含代码块标记 ` ``` `
- 包含 Markdown 链接 `[text](url)`
- 包含粗体标记 `**text**`

## 后续优化方向

1. **完整集成 AnswerPlanner** - 解决循环依赖后完全集成
2. **添加流式 Markdown 渲染** - 支持渐进式展示生成中的答案
3. **Markdown 主题优化** - 根据用户偏好调整样式
4. **答案结构优化** - 基于用户反馈迭代改进规划策略
5. **引用增强** - 让引用支持悬停预览和点击跳转

## 常见问题

### Q: 为什么不直接修改 agentic_graph.py？

A: 为了确保现有系统的稳定性，采用了增量升级策略。agentic_graph.py 保持原样，新增的模块可以独立使用和测试。

### Q: 前端已经有 Markdown 渲染了吗？

A: 是的！前端 MarkdownRenderer 组件已经创建并集成到 MessageBubble 中，只要答案内容包含 Markdown，就会自动渲染。

### Q: 如何强制使用/不使用 Markdown 渲染？

A: Markdown 是自动检测的。如果需要强制渲染，可以：
- 确保内容包含 Markdown 特征（如 `##` 标题）
- 或修改 MessageBubble 的 `isMarkdownContent()` 逻辑

### Q: 安全方面有什么考虑？

A: 前端使用了 `rehype-sanitize` 过滤 HTML，禁止危险标签和脚本，外部链接都有适当的 rel 属性。

## 总结

本次升级完成了以下内容：

✅ **AnswerPlan 数据模型** - 结构化答案规划
✅ **AnswerPlanner** - 智能规划答案结构
✅ **AnswerGenerator** - 生成完整 Markdown 答案
✅ **AnswerResponse 模型** - 增强的响应格式
✅ **前端 MarkdownRenderer** - 安全美观的渲染
✅ **MessageBubble 集成** - 自动检测并渲染 Markdown
✅ **安全措施** - HTML 过滤和链接安全

现有系统保持完全兼容，可以逐步采用新功能！
