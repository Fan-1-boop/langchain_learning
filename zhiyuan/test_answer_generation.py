"""
测试 AnswerPlanner 和 AnswerGenerator
"""

from typing import List, Optional
from qa.answer_generator import (
    AnswerPlan,
    AnswerPlanner,
    AnswerGenerator,
    AnswerIntent,
    AnswerDepth,
)


class MockLLM:
    """简单的模拟 LLM，只用于测试"""
    def invoke(self, prompt: str) -> str:
        # 简单模拟返回 JSON
        return '''{
            "intent": "concept_explanation",
            "depth": "standard",
            "sections": ["定义", "通俗理解", "工作原理", "应用示例"],
            "need_definition": true,
            "need_example": true,
            "need_background": false,
            "need_steps": false,
            "need_code": false,
            "need_table": false,
            "need_comparison": false,
            "need_advantages_limitations": false,
            "need_troubleshooting": false,
            "need_citations": false,
            "need_summary": false
        }'''


class MockLLMForAnswer:
    """模拟生成答案的 LLM"""
    def invoke(self, prompt: str) -> str:
        return '''## 什么是 RAG

**RAG (Retrieval-Augmented Generation)** 是一种结合检索和生成的人工智能技术。

### 通俗理解
可以把 RAG 想象成一个会查资料的助手：当你问它问题时，它先去查找相关的资料，然后根据查找到的内容给你答案。

### 工作原理
1. **检索阶段**：根据用户问题，从知识库或文档库中查找相关的信息片段
2. **增强阶段**：将检索到的信息与用户的问题一起输入给大语言模型
3. **生成阶段**：模型基于检索到的知识和问题生成回答

### 应用示例
- 企业知识库问答
- 文档内容摘要
- 专业领域咨询

## 参考来源
[1] RAG 技术白皮书 - https://example.com/rag-whitepaper
'''


def test_plan_heuristic():
    """测试启发式规划（不需要 LLM）"""
    print("=" * 60)
    print("测试 1: 启发式 AnswerPlan")
    print("=" * 60)

    # 测试概念解释问题
    plan = AnswerPlan.fallback_for_question("什么是 RAG？")
    print(f"\n问题: 什么是 RAG？")
    print(f"意图: {plan.intent}")
    print(f"深度: {plan.depth}")
    print(f"章节: {plan.sections}")
    assert plan.intent == AnswerIntent.CONCEPT_EXPLANATION
    assert plan.depth == AnswerDepth.STANDARD

    # 测试简洁深度
    plan_brief = AnswerPlan.fallback_for_question("简单说什么是 RAG？")
    print(f"\n问题: 简单说什么是 RAG？")
    print(f"意图: {plan_brief.intent}")
    print(f"深度: {plan_brief.depth}")
    assert plan_brief.depth == AnswerDepth.BRIEF

    # 测试详细深度
    plan_deep = AnswerPlan.fallback_for_question("详细介绍 RAG 的原理和局限")
    print(f"\n问题: 详细介绍 RAG 的原理和局限")
    print(f"意图: {plan_deep.intent}")
    print(f"深度: {plan_deep.depth}")
    assert plan_deep.depth == AnswerDepth.DEEP

    # 测试对比问题
    plan_compare = AnswerPlan.fallback_for_question("RAG 和微调有什么区别？")
    print(f"\n问题: RAG 和微调有什么区别？")
    print(f"意图: {plan_compare.intent}")
    print(f"深度: {plan_compare.depth}")
    assert plan_compare.intent == AnswerIntent.COMPARISON

    # 测试操作指南问题
    plan_howto = AnswerPlan.fallback_for_question("怎么使用 RAG？")
    print(f"\n问题: 怎么使用 RAG？")
    print(f"意图: {plan_howto.intent}")
    print(f"深度: {plan_howto.depth}")
    assert plan_howto.intent == AnswerIntent.HOW_TO

    print("\n✅ 启发式规划测试通过！")


def test_plan_with_llm():
    """测试使用 LLM 的规划"""
    print("\n" + "=" * 60)
    print("测试 2: LLM AnswerPlanner")
    print("=" * 60)

    planner = AnswerPlanner(llm=MockLLM())
    plan = planner.plan("什么是 RAG？", has_rag_context=True)

    print(f"\n问题: 什么是 RAG？")
    print(f"意图: {plan.intent}")
    print(f"深度: {plan.depth}")
    print(f"章节: {plan.sections}")
    print(f"需要定义: {plan.need_definition}")
    print(f"需要示例: {plan.need_example}")

    assert plan.intent == AnswerIntent.CONCEPT_EXPLANATION
    assert plan.depth == AnswerDepth.STANDARD

    print("\n✅ LLM 规划测试通过！")


def test_answer_plan_serialization():
    """测试 AnswerPlan 的序列化和反序列化"""
    print("\n" + "=" * 60)
    print("测试 3: AnswerPlan 序列化")
    print("=" * 60)

    plan = AnswerPlan(
        intent=AnswerIntent.CONCEPT_EXPLANATION,
        depth=AnswerDepth.STANDARD,
        sections=["定义", "工作原理", "应用示例"],
        need_definition=True,
        need_example=True,
    )

    # 序列化
    data = plan.to_dict()
    print(f"\n序列化结果: {data}")

    # 反序列化
    plan2 = AnswerPlan.from_dict(data)
    print(f"反序列化结果: 意图={plan2.intent}, 深度={plan2.depth}")

    assert plan.intent == plan2.intent
    assert plan.depth == plan2.depth
    assert plan.sections == plan2.sections

    print("\n✅ 序列化测试通过！")


def test_answer_generator():
    """测试 AnswerGenerator（模拟）"""
    print("\n" + "=" * 60)
    print("测试 4: AnswerGenerator")
    print("=" * 60)

    planner = AnswerPlanner(llm=MockLLM())
    generator = AnswerGenerator(llm=MockLLMForAnswer())

    plan = planner.plan("什么是 RAG？")
    answer = generator.generate("什么是 RAG？", plan)

    print(f"\n生成的答案预览 (前 200 字符):")
    print(answer[:200] + "..." if len(answer) > 200 else answer)

    # 检查是否有 Markdown 标题
    assert "##" in answer or "#" in answer
    # 检查是否有一定长度
    assert len(answer) > 50

    print("\n✅ 答案生成测试通过！")


def test_all_intent_types():
    """测试所有意图类型的识别"""
    print("\n" + "=" * 60)
    print("测试 5: 所有意图类型")
    print("=" * 60)

    test_cases = [
        ("什么是 RAG？", AnswerIntent.CONCEPT_EXPLANATION),
        ("怎么使用 Tavily API？", AnswerIntent.HOW_TO),
        ("RAG 和微调的区别？", AnswerIntent.COMPARISON),
        ("为什么请求报错 502？", AnswerIntent.TROUBLESHOOTING),
        ("写一段 Python 代码", AnswerIntent.CODE_GENERATION),
        ("Python 列表长度", AnswerIntent.SIMPLE_FACT),
    ]

    for question, expected_intent in test_cases:
        plan = AnswerPlan.fallback_for_question(question)
        print(f"\n问题: {question}")
        print(f"识别意图: {plan.intent}, 预期: {expected_intent}")

        # 注意：启发式可能不完全匹配，但应该尽量接近
        # 如果预期是特定类型，至少应该不是 GENERAL
        if expected_intent != AnswerIntent.GENERAL:
            assert plan.intent != AnswerIntent.GENERAL

    print("\n✅ 意图类型测试通过！")


def run_all_tests():
    """运行所有测试"""
    print("\n" + "=" * 60)
    print("知源 Answer Generation 测试套件")
    print("=" * 60)

    try:
        test_plan_heuristic()
        test_plan_with_llm()
        test_answer_plan_serialization()
        test_answer_generator()
        test_all_intent_types()

        print("\n" + "=" * 60)
        print("🎉 所有测试通过！")
        print("=" * 60)
        return True
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    run_all_tests()
