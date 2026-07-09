"""在线论文/URL 摄入：DoclingLoader 提取文 + 图 + 表。

移植自 resume_project 的 官方示例.py。
多模态 TODO：Docling 可抽取图片/表格，当前仅取文本切分入库；
后续把图/表也走 kb.embeddings.embed_image 入库。
"""
from pathlib import Path
from typing import List, Optional
from urllib.parse import urlparse

from langchain_core.documents import Document
from langchain_docling.loader import DoclingLoader


def _is_arxiv_url(url: str) -> bool:
    """判断是否为 arXiv URL。"""
    parsed = urlparse(url)
    return "arxiv.org" in parsed.netloc


def _load_with_pypdf(url: str) -> List[Document]:
    """使用 PyPDF 轻量加载 PDF（适用于 arXiv 等纯文本论文）。"""
    from langchain_community.document_loaders import PyPDFLoader
    import tempfile
    import requests

    print("  检测到 arXiv 论文，使用 PyPDF 轻量加载模式（更快）...")

    # 下载 PDF 到临时文件
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
        response = requests.get(url, stream=True, timeout=60)
        response.raise_for_status()
        for chunk in response.iter_content(chunk_size=8192):
            f.write(chunk)
        temp_path = f.name

    try:
        loader = PyPDFLoader(temp_path)
        docs = loader.load()
        # 更新 metadata 中的 source
        for doc in docs:
            doc.metadata["source"] = url
            if "page" in doc.metadata:
                doc.metadata["page_number"] = doc.metadata["page"] + 1  # 从1开始
        return docs
    finally:
        import os
        try:
            os.unlink(temp_path)
        except:
            pass


def load_online_doc(file_path: str, chunk_size: int = 1500, chunk_overlap: int = 200, use_fast_loader: bool = True) -> List[Document]:
    """加载在线文档（支持 URL / 本地文件），切分后返回文本块。

    file_path 示例：https://arxiv.org/pdf/2408.09869

    Args:
        use_fast_loader: 对于 arXiv URL 优先使用轻量快速加载器
    """
    from kb.splitter import make_splitter
    splitter = make_splitter(chunk_size=chunk_size, chunk_overlap=chunk_overlap)

    # 根据参数判断模式
    if chunk_size == 3000:
        mode_desc = "快速模式（大块3000）"
    elif chunk_size == 800:
        mode_desc = "精细模式（小块800）"
    else:
        mode_desc = "平衡模式（块1500）"
    print(f"  切分策略：{mode_desc}（URL默认）")

    # 对于 arXiv URL，优先使用轻量加载器
    if use_fast_loader and _is_arxiv_url(file_path):
        try:
            docs = _load_with_pypdf(file_path)
            all_splits: List[Document] = []
            for doc in docs:
                for split in splitter.split_documents([doc]):
                    split.metadata.setdefault("source", file_path)
                    split.metadata.setdefault("modality", "text")
                    all_splits.append(split)
            print(f"PyPDF 轻量加载并切分完成：共 {len(all_splits)} 个文本块")
            return all_splits
        except Exception as e:
            print(f"  轻量加载失败，回退到 Docling：{e}")

    #  fallback 到 DoclingLoader
    print("  使用 Docling 完整加载模式...")
    loader = DoclingLoader(file_path=file_path)

    all_splits: List[Document] = []
    for document in loader.lazy_load():
        source = document.metadata.get("source", file_path)
        for split in splitter.split_documents([document]):
            split.metadata.setdefault("source", source)
            split.metadata.setdefault("modality", "text")
            all_splits.append(split)

    print(f"Docling 加载并切分完成：共 {len(all_splits)} 个文本块")
    return all_splits
