
"""简单测试：只测关键函数。"""

from qa.pipeline import AnswerOrchestrator

print("=== 简单调试 ===")

orch = AnswerOrchestrator()

# 测试简单匹配
print("\n--- 简单匹配测试 ---")

question = "什么是加群？"
doc1 = "线性子空间的运算包括交、以及和。"
doc2 = "这是完全不相关的文档。"

match1 = orch._simple_match(orch._normalize_terms(question), orch._normalize_terms(doc1))
match2 = orch._simple_match(orch._normalize_terms(question), orch._normalize_terms(doc2))

print("问题:", question)
print("文档1:", doc1, "-> 匹配?", match1)
print("文档2:", doc2, "-> 匹配?", match2)

print("\n--- 端到端测试 ---")
result = orch.answer("什么是加群？")
print("回答来源:", result.answer_source)
print("回答:", result.answer[:100] if result.answer else "")

print("\n=== 完成 ===")

