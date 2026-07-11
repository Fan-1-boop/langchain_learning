#!/usr/bin/env python3
"""
简单测试脚本 - 验证新增的 AnswerPlan 和响应模型
不需要 LLM，只测试数据结构和基本逻辑
"""

import sys
from pathlib import Path

# 添加项目路径
zhiyuan_root = Path(__file__).parent
sys.path.insert(0, str(zhiyuan_root))


def test_answer_plan_basics():
    """测试 AnswerPlan 基本功能"""
    print("\n=== 测试 1: AnswerPlan 基本功能 ===")

    from qa.answer_generator import AnswerPlan, AnswerIntent, AnswerDepth

    # 创建基本规划
    plan = AnswerPlan(
        intent=AnswerIntent.CONCEPT_EXPLANATION,
        depth=AnswerDepth.STANDARD,
        sections=["定义", "通俗理解", "工作原理"],
        need_definition=True,
        need_example=True,
    )

    print(f"✓ 创建 AnswerPlan 成功")
    print(f"  意图: {plan.intent}")
    print(f"  深度: {plan.depth}")
    print(f"  章节: {plan.sections}")
    print(f"  需要定义: {plan.need_definition}")

    # 测试序列化
    plan_dict = plan.to_dict()
    print(f"✓ 序列化成功")

    # 测试反序列化
    plan2 = AnswerPlan.from_dict(plan_dict)
    assert plan.intent == plan2.intent
    assert plan.depth == plan2.depth
    assert plan.sections == plan2.sections
    print(f"✓ 反序列化成功")

    return True


def test_fallback_planner():
    """测试启发式规划器"""
    print("\n=== 测试 2: 启发式规划 ===")

    from qa.answer_generator import AnswerPlan, AnswerIntent, AnswerDepth

    test_cases = [
        ("什么是 RAG？", AnswerIntent.CONCEPT_EXPLANATION),
        ("怎么使用 Python？", AnswerIntent.HOW_TO),
        ("Python 和 JavaScript 的区别？", AnswerIntent.COMPARISON),
        ("为什么程序报错？", AnswerIntent.TROUBLESHOOTING),
        ("简单说什么是 AI？", AnswerIntent.CONCEPT_EXPLANATION),
        ("详细解释深度学习", AnswerIntent.CONCEPT_EXPLANATION),
    ]

    all_passed = True
    for question, expected_intent in test_cases:
        plan = AnswerPlan.fallback_for_question(question)
        print(f"\n问题: {question}")
        print(f"  识别意图: {plan.intent} (期望: {expected_intent})")
        print(f"  深度: {plan.depth}")
        print(f"  章节: {plan.sections}")

        # 检查是否合理
        if len(plan.sections) > 0:
            print(f"  ✓ 章节规划合理")
        else:
            print(f"  ⚠ 没有规划章节")
            all_passed = False

    return all_passed


def test_response_models():
    """测试响应模型"""
    print("\n=== 测试 3: 响应模型 ===")

    from qa.response_models import (
        AnswerResponse,
        AnswerMetadata,
        CitationResponse,
        AnswerFormat,
        AnswerType,
    )

    # 创建引用
    citation1 = CitationResponse(
        id=1,
        title="RAG 技术白皮书",
        url="https://example.com/rag",
        publisher="AI 实验室",
        excerpt="RAG 是检索增强生成...",
    )
    print(f"✓ 创建 CitationResponse")

    # 创建元数据
    metadata = AnswerMetadata(
        intent="concept_explanation",
        depth="standard",
        used_rag=True,
        used_web_search=False,
        answer_source="knowledge_base",
    )
    print(f"✓ 创建 AnswerMetadata")

    # 创建完整响应
    response = AnswerResponse(
        type=AnswerType.ANSWER,
        format=AnswerFormat.MARKDOWN,
        answer="## 什么是 RAG\n\n**RAG** 是...",
        citations=[citation1],
        metadata=metadata,
        answer_source="knowledge_base",
        references=[],
        save_candidate=None,
    )
    print(f"✓ 创建 AnswerResponse")

    # 测试序列化
    resp_dict = response.to_dict()
    print(f"✓ 序列化成功")

    # 测试简单响应
    simple_resp = AnswerResponse.create_simple(
        "这是简单答案",
        answer_source="knowledge_base",
        format=AnswerFormat.PLAIN_TEXT,
    )
    print(f"✓ 创建简单响应成功")

    # 测试错误响应
    error_resp = AnswerResponse.create_error("发生错误", answer_source="system")
    print(f"✓ 创建错误响应成功")

    return True


def test_enum_values():
    """测试枚举值"""
    print("\n=== 测试 4: 枚举值 ===")

    from qa.answer_generator import AnswerIntent, AnswerDepth
    from qa.response_models import AnswerFormat, AnswerType

    print(f"AnswerIntent 类型: {list(AnswerIntent)}")
    print(f"AnswerDepth 类型: {list(AnswerDepth)}")
    print(f"AnswerFormat 类型: {list(AnswerFormat)}")
    print(f"AnswerType 类型: {list(AnswerType)}")

    # 测试值访问
    assert AnswerIntent.CONCEPT_EXPLANATION.value == "concept_explanation"
    assert AnswerDepth.STANDARD.value == "standard"
    assert AnswerFormat.MARKDOWN.value == "markdown"
    assert AnswerType.ANSWER.value == "answer"

    print(f"✓ 枚举值正确")

    return True


def main():
    """运行所有测试"""
    print("=" * 60)
    print("知源新增模块 - 基础功能测试")
    print("=" * 60)

    results = []

    try:
        results.append(("AnswerPlan 基本功能", test_answer_plan_basics()))
    except Exception as e:
        print(f"✗ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        results.append(("AnswerPlan 基本功能", False))

    try:
        results.append(("启发式规划", test_fallback_planner()))
    except Exception as e:
        print(f"✗ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        results.append(("启发式规划", False))

    try:
        results.append(("响应模型", test_response_models()))
    except Exception as e:
        print(f"✗ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        results.append(("响应模型", False))

    try:
        results.append(("枚举值", test_enum_values()))
    except Exception as e:
        print(f"✗ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        results.append(("枚举值", False))

    # 总结
    print("\n" + "=" * 60)
    print("测试总结")
    print("=" * 60)

    passed = sum(1 for _, ok in results if ok)
    total = len(results)

    for name, ok in results:
        status = "✓ 通过" if ok else "✗ 失败"
        print(f"{name}: {status}")

    print(f"\n总计: {passed}/{total} 通过")

    if passed == total:
        print("\n🎉 所有测试通过！")
        return 0
    else:
        print(f"\n⚠ 有 {total - passed} 个测试失败")
        return 1


if __name__ == "__main__":
    sys.exit(main())
