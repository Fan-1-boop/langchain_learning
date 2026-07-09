"""多模态混合检索器：向量相似度为主 + 关键词为辅。

跨模态检索（文问->文+图、图问->图+文）依赖图像向量化入库后自动生效；
当前图像向量化未实现，文本检索已可用，图像路径打通后即跨模态。
"""
from typing import List

from langchain_core.documents import Document

from kb.vectorstore import get_vectorstore


def get_retriever(k: int = 10):
    """向量检索器。"""
    return get_vectorstore().as_retriever(
        search_type="similarity",
        search_kwargs={"k": k},
    )


def keyword_fallback(query: str, all_docs: List[Document], k: int = 5) -> List[Document]:
    """关键词匹配兜底：术语/公式向量搜不准时用。

    TODO: 当前遍历传入 all_docs 做命中；后续可接 BM25 做更稳的稀疏检索。
    """
    if not all_docs:
        return []
    hits = [d for d in all_docs if any(w in d.page_content for w in query.split())]
    return hits[:k] if hits else all_docs[:k]
