
"""快速检查知识库内容。"""
from kb.vectorstore import get_vectorstore
from typing import List, Dict, Any


def check_kb_contents() -> Dict[str, Any]:
    """检查知识库内容，返回结构化信息。"""
    vs = get_vectorstore()
    collection_name = vs._collection.name
    doc_count = vs._collection.count()

    result = {
        "collection_name": collection_name,
        "doc_count": doc_count,
        "sources": [],
        "source_pages": {},
    }

    if doc_count > 0:
        res = vs._collection.get()
        sources = {}
        for meta in res["metadatas"]:
            source = meta.get("source", "未知来源")
            page = meta.get("page", "?")
            if source not in sources:
                sources[source] = []
            sources[source].append(page)

        for source, pages in sorted(sources.items()):
            result["sources"].append(source)
            result["source_pages"][source] = sorted(str(p) for p in pages)

    return result


def format_kb_summary(kb_info: Dict[str, Any]) -> str:
    """将知识库信息格式化为易读的文本。"""
    lines = []
    lines.append(f"📚 知识库状态")
    lines.append(f"   集合名: {kb_info['collection_name']}")
    lines.append(f"   文档片段数: {kb_info['doc_count']}")

    if kb_info["doc_count"] == 0:
        lines.append("\n   知识库当前为空。")
        return "\n".join(lines)

    lines.append(f"\n📄 包含的文档 ({len(kb_info['sources'])} 个):")
    for source in kb_info["sources"]:
        pages = kb_info["source_pages"][source]
        page_info = f" (共 {len(pages)} 页)"
        lines.append(f"   - {source}{page_info}")

    return "\n".join(lines)



