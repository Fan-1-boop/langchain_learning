
"""调试脚本：看看知识库检索和相关判断是怎么工作的。"""

from kb.store import ChromaKnowledgeStore
from config import Settings

print("=== 知源调试 ===\n")

# 1. 初始化 store
store = ChromaKnowledgeStore()

# 2. 测试问题
test_questions = [
    "什么是加群？",
    "什么是和空间？",
    "线性子空间的交是什么？",
]

for question in test_questions:
    print(f"\n{'='*60}")
    print(f"问题: {question}")
    print(f"{'='*60}")

    # 检索
    hits = store.retrieve(question)
    print(f"\n检索到 {len(hits)} 条结果\n")

    for i, hit in enumerate(hits, 1):
        print(f"--- 片段 {i} ---")
        print(f"来源: {hit.document.metadata.get('source', '')}")
        print(f"页码: {hit.document.metadata.get('page', '')}")
        print(f"内容:\n{hit.document.page_content[:200]}...\n")

print("\n=== 完成 ===")

