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

    # 归一化查询
    q = query.lower()

    # 术语映射
    term_map = {
        "加群": "和",
        "和群": "和",
        "交群": "交",
    }
    for old, new in term_map.items():
        if old in q:
            q = q.replace(old, new)

    # 提取查询关键词（单个中文词也拆）
    query_chars = {c for c in q if "一" <= c <= "鿿"}
    query_words = q.split()
    query_terms = query_chars | set(query_words)

    # 简单评分：匹配到多少个字符/词
    scored = []
    for doc in all_docs:
        text = doc.page_content.lower()
        score = 0
        for term in query_terms:
            if term and term in text:
                score += 1
        if score > 0:
            scored.append((score, doc))

    # 按分数排序
    scored.sort(key=lambda x: x[0], reverse=True)
    hits = [doc for (score, doc) in scored]

    return hits[:k] if hits else all_docs[:k]
