
"""完整端到端调试：模拟 answer() 的整个流程。"""

from qa.pipeline import AnswerOrchestrator

print("=== 知源完整调试 ===\n")

# 初始化
orch = AnswerOrchestrator()

# 测试问题
test_questions = [
    "你好",
    "什么是加群？",
    "什么是和空间？",
    "线性子空间的交是什么？",
]

for question in test_questions:
    print(f"\n{'='*60}")
    print(f"问题: {question}")
    print(f"{'='*60}")

    # 测试闲聊判断
    is_chitchat = orch._is_chitchat(question)
    print(f"\n闲聊判断: {is_chitchat}")

    if is_chitchat:
        print(f"闲聊回复: {orch._generate_chitchat_reply(question)}")
        continue

    # 检索
    hits = orch.store.retrieve(question)
    print(f"\n检索到 {len(hits)} 条结果")

    # 测试相关性判断
    has_relevant = orch._has_relevant_kb_content(question, hits)
    print(f"关键词判断相关: {has_relevant}")

    # 看看关键词
    q_keywords = orch._extract_keywords(orch._normalize_terms(question.lower()))
    print(f"问题关键词: {sorted(q_keywords)[:10]}")

    if hits:
        for i, hit in enumerate(hits[:2], 1):
            doc_text = orch._normalize_terms(hit.document.page_content.lower())
            doc_keywords = orch._extract_keywords(doc_text)
            overlap = q_keywords & doc_keywords
            print(f"\n片段 {i} 关键词重叠: {sorted(overlap)}")
            print(f"文档前100字: {hit.document.page_content[:100]}")

print("\n=== 完成 ===")

