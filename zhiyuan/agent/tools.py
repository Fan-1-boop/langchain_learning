"""进程内工具：多模态 RAG 检索 + KB 管理（写操作触发 HITL）。

设计原则：操作自有数据/状态的工具留在进程内，共享 Chroma 连接。
读操作（rag_search）不中断；写操作（kb_add_source / kb_delete_source）走 HITL。
"""
from pathlib import Path
from typing import List, Optional

from langchain.tools import tool
from langchain_core.documents import Document

from chains.rag_chain import build_rag_chain
from agent.hitl import confirm_write
from kb.vectorstore import get_vectorstore
from kb.smart_splitter import make_smart_splitter, SplitterMode


def _load_and_split_source(path: str, mode: Optional[SplitterMode] = None) -> List[Document]:
    """根据来源类型加载并切分文档。

    Args:
        path: 文件路径或URL
        mode: 切分模式（fast/balanced/fine），None则自动估算
    """
    path_lower = path.lower()

    # 1. 在线 URL
    if path_lower.startswith("http://") or path_lower.startswith("https://"):
        from ingest.docling_loader import load_online_doc
        # URL 无法判断大小，默认用 balanced 或用户指定的 mode
        use_fast_loader = (mode == SplitterMode.FAST)
        if mode == SplitterMode.FAST:
            return load_online_doc(path, chunk_size=3000, chunk_overlap=200, use_fast_loader=True)
        elif mode == SplitterMode.FINE:
            return load_online_doc(path, chunk_size=800, chunk_overlap=150, use_fast_loader=False)
        else:
            return load_online_doc(path, chunk_size=1500, chunk_overlap=200, use_fast_loader=True)

    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"文件不存在：{path}")

    # 2. PDF 文件
    if path_lower.endswith(".pdf"):
        from ingest.ocr_pipeline import load_documents_with_cache
        docs = load_documents_with_cache(p)
        # 获取 PDF 页数
        try:
            from pypdf import PdfReader
            reader = PdfReader(str(p))
            page_count = len(reader.pages)
        except:
            page_count = None
        # 使用智能分块
        splitter, desc = make_smart_splitter(mode=mode, file_path=p, page_count=page_count)
        print(f"  切分策略：{desc}")
        return splitter.split_documents(docs)

    # 3. PPTX 文件
    if path_lower.endswith(".pptx"):
        from ingest.pptx_loader import load_pptx
        docs = load_pptx(path)
        splitter, desc = make_smart_splitter(mode=mode, file_path=p)
        print(f"  切分策略：{desc}")
        splits = splitter.split_documents(docs)
        # 确保 source metadata 正确设置
        for split in splits:
            split.metadata.setdefault("source", path)
            split.metadata.setdefault("modality", "text")
        return splits

    # 4. 文本文件（md/txt）
    if path_lower.endswith(".md") or path_lower.endswith(".txt"):
        from ingest.text_loader import load_text
        docs = load_text(path)
        splitter, desc = make_smart_splitter(mode=mode, file_path=p)
        print(f"  切分策略：{desc}")
        splits = splitter.split_documents(docs)
        # 确保 source metadata 正确设置
        for split in splits:
            split.metadata.setdefault("source", path)
            split.metadata.setdefault("modality", "text")
        return splits

    raise ValueError(f"不支持的文件类型：{path}（支持 .pdf/.pptx/.md/.txt/URL）")


@tool
def rag_search(query: str) -> str:
    """从知识库检索并回答。当问题与已入库文档相关时使用。

    Args:
        query: 用户的提问。
    """
    chain = build_rag_chain()
    return chain.invoke(query)


@tool
def kb_add_source(path: str, mode: Optional[str] = None) -> str:
    """把一个文档来源加入知识库。

    支持 PDF / PPTX / md / txt / 在线 URL。

    Args:
        path: 文件路径或URL
        mode: 切分模式（可选）：
            - "fast"：快速模式（大块，适合大文档）
            - "balanced"：平衡模式（默认）
            - "fine"：精细模式（小块，适合小文档）
            不指定则自动根据文件大小/页数估算
    """
    # 先检查是否已存在
    vs = get_vectorstore()
    existing = vs._collection.get(where={"source": path})
    if existing and len(existing["ids"]) > 0:
        return f"⚠️ 该来源已在知识库中：{path}\n（已有 {len(existing['ids'])} 个文本块）"

    # 解析模式
    splitter_mode = None
    if mode:
        mode_lower = mode.lower()
        if mode_lower == "fast":
            splitter_mode = SplitterMode.FAST
        elif mode_lower == "fine":
            splitter_mode = SplitterMode.FINE
        elif mode_lower == "balanced":
            splitter_mode = SplitterMode.BALANCED

    try:
        # 加载并切分文档
        splits = _load_and_split_source(path, mode=splitter_mode)
        if not splits:
            return f"没有可入库的内容：{path}"

        # 写入 Chroma
        vs.add_documents(splits)

        return f"✅ 成功入库：{path}\n共 {len(splits)} 个文本块已加入知识库。"

    except Exception as e:
        return f"❌ 入库失败：{path}\n错误：{type(e).__name__}: {e}"


@tool
def kb_delete_source(source: str) -> str:
    """从知识库删除某来源的全部内容（需人工审批）。

    Args:
        source: 来源路径或标识。
    """
    if not confirm_write(f"确认从知识库删除来源？\n  {source}"):
        return "用户取消了删除。"

    try:
        vs = get_vectorstore()
        # 使用 Chroma 的 where 条件删除指定来源
        vs.delete(where={"source": source})
        return f"✅ 已从知识库删除来源：{source}"

    except Exception as e:
        return f"❌ 删除失败：{source}\n错误：{type(e).__name__}: {e}"


def get_tools():
    """返回进程内工具列表。"""
    return [rag_search, kb_add_source, kb_delete_source]
