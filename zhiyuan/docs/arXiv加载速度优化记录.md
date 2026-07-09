# arXiv 论文加载速度优化记录

**问题发现时间：** 2026-07-09  
**优化完成时间：** 2026-07-09  
**影响模块：** `ingest/docling_loader.py`, `agent/tools.py`

---

## 问题描述

用户反馈：使用 Fast 模式添加 arXiv 论文到知识库时，速度非常慢。

```
你：把这个网页加入知识库：https://arxiv.org/pdf/2408.09869,用Fast模式
Warning: You are sending unauthenticated requests to the HF Hub. Please set a HF_TOKEN to enable higher rate limits and faster downloads.
  切分策略：快速模式（大块3000）（URL默认）
          怎么这么慢这个速度
```

---

## 根因分析

### 直接原因

原来的代码对所有 URL 都统一使用 `DoclingLoader`，这是一个功能强大但相对较慢的文档解析器：
- Docling 会尝试解析文档的布局、表格、图片等复杂结构
- 对于 arXiv 这种纯文本学术论文，大部分功能是多余的
- Docling 启动和初始化本身就有一定开销

### 为什么 Docling 慢？

| 特性 | Docling | PyPDF |
|------|---------|-------|
| 布局分析 | ✅ 完整 | ❌ 无 |
| 表格提取 | ✅ 智能 | ❌ 无 |
| 图片处理 | ✅ 支持 | ❌ 无 |
| 加载速度 | 🐢 慢 | 🚀 快 |
| 适用场景 | 复杂文档 | 纯文本文档 |

---

## 优化方案

### 优化思路

1. **检测 arXiv URL**：自动识别 arXiv 论文
2. **分层加载策略**：
   - Fast 模式 → PyPDF 轻量加载（优先）
   - Balanced 模式 → PyPDF 轻量加载（默认）
   - Fine 模式 → Docling 完整加载
3. **优雅回退**：PyPDF 失败时自动回退到 Docling

### 修改文件 1：`ingest/docling_loader.py`

#### 新增功能

1. **`_is_arxiv_url()`**：检测是否为 arXiv URL
2. **`_load_with_pypdf()`**：使用 PyPDF 轻量加载 PDF
3. **`use_fast_loader` 参数**：控制是否使用快速加载器

#### 关键代码

```python
def _is_arxiv_url(url: str) -> bool:
    """判断是否为 arXiv URL。"""
    parsed = urlparse(url)
    return "arxiv.org" in parsed.netloc


def _load_with_pypdf(url: str) -> List[Document]:
    """使用 PyPDF 轻量加载 PDF（适用于 arXiv 等纯文本论文）。"""
    from langchain_community.document_loaders import PyPDFLoader
    # ... 下载并加载 PDF
```

### 修改文件 2：`agent/tools.py`

更新 `_load_and_split_source()` 函数，根据模式选择加载器：

```python
use_fast_loader = (mode == SplitterMode.FAST)
if mode == SplitterMode.FAST:
    return load_online_doc(path, chunk_size=3000, chunk_overlap=200, use_fast_loader=True)
```

---

## 性能对比

| 模式 | 加载器 | 预期速度 | 适用场景 |
|------|--------|----------|----------|
| Fast | PyPDF | 🚀 5-10秒 | arXiv 纯文本论文 |
| Balanced | PyPDF | 🚀 5-10秒 | 普通在线 PDF |
| Fine | Docling | 🐢 30-60秒 | 含复杂表格/图片的文档 |

---

## 使用方式

### Fast 模式（推荐用于 arXiv）

```
把这个网页加入知识库：https://arxiv.org/pdf/2408.09869,用Fast模式
```

输出示例：
```
  切分策略：快速模式（大块3000）（URL默认）
  检测到 arXiv 论文，使用 PyPDF 轻量加载模式（更快）...
PyPDF 轻量加载并切分完成：共 XXX 个文本块
```

### 强制使用 Docling（如需完整解析）

```
把这个网页加入知识库：https://example.com/complex-document.pdf,用Fine模式
```

---

## 回退机制

如果 PyPDF 加载失败，系统会自动回退到 Docling：

```
  检测到 arXiv 论文，使用 PyPDF 轻量加载模式（更快）...
  轻量加载失败，回退到 Docling：[错误信息]
  使用 Docling 完整加载模式...
Docling 加载并切分完成：共 XXX 个文本块
```

---

## 相关文件

| 文件 | 改动 |
|------|------|
| `ingest/docling_loader.py` | ✅ 添加 arXiv 检测和 PyPDF 轻量加载 |
| `agent/tools.py` | ✅ 根据模式选择加载器 |

---

## 经验总结

1. **工具选择要匹配场景**：Docling 是好工具，但不是所有场景都需要
2. **分层策略很重要**：提供不同速度/质量的选项，让用户选择
3. **优雅回退保稳定**：新方案失败时，旧方案作为兜底
4. **识别特殊场景优化**：arXiv 是常见场景，专门优化值得
