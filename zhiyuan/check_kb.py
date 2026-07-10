
"""快速检查知识库内容。"""
from kb.vectorstore import get_vectorstore
from typing import List

def check_kb_contents() ->List[str]:
    vs = get_vectorstore()
    print(f"=== 知源知识库状态 ===")
    print(f"集合名: {vs._collection.name}")
    print(f"文档总数: {vs._collection.count()}")

    doc=[]

    if vs._collection.count() > 0:
        print("\n=== 所有文档元数据 ===")
        res = vs._collection.get()
        sources = {}
        for meta in res["metadatas"]:
            source = meta.get("source", "未知来源")
            page = meta.get("page", "?")
            if source not in sources:
                sources[source] = []
            sources[source].append(page)

        for source, pages in sorted(sources.items()):
            pages = sorted(str(p) for p in pages)
            # print(f"- {source} (共 {len(pages)} 页: {', '.join(pages[:10])}{'...' if len(pages) > 10 else ''})")
            doc.append(source)
        

        # print(f"\n=== 文档片段预览 (前3条) ===")
        # for i, (text, meta) in enumerate(zip(res["documents"][:3], res["metadatas"][:3]), 1):
        #     print(f"\n--- 片段 {i} | 第 {meta.get('page','?')} 页 | {meta.get('source','')} ---")
        #     print(text[:300] + "..." if len(text) > 300 else text)
    # else:
    #     print("\n知识库为空。")
    return doc



