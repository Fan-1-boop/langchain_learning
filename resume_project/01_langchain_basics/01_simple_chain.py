"""
LangChain 基础示例：简单的文本处理链
演示 LCEL（LangChain Expression Language）的基本用法
"""

from langchain_core.prompts import PromptTemplate
from langchain_openai import ChatOpenAI
from langchain_core.output_parsers import StrOutputParser
import os


def create_summarization_chain():
    """创建一个文本总结链"""
    llm = ChatOpenAI(
        model="deepseek-chat",
        api_key=os.getenv("deepseek_api_key"),
        base_url="https://api.deepseek.com",
        temperature=0.7
    )

    prompt = PromptTemplate.from_template(
        "请总结以下文本，用简洁的语言概括核心内容：\n{text}"
    )

    chain = prompt | llm | StrOutputParser()
    return chain


def create_polishing_chain():
    """创建一个文本润色链"""
    from langchain.chat_models import init_chat_model

    llm = init_chat_model(
        model="deepseek-chat",
        api_key=os.getenv("deepseek_api_key"),
        base_url="https://api.deepseek.com",
        model_provider="openai"
    )

    prompt = PromptTemplate.from_template(
        "请润色下面这段文字，使其更加通顺流畅：\n{text}"
    )

    chain = prompt | llm | StrOutputParser()
    return chain


if __name__ == "__main__":
    print("=" * 60)
    print("LangChain 基础链演示")
    print("=" * 60)

    # 测试总结功能
    print("\n1. 文本总结")
    print("-" * 60)
    summarizer = create_summarization_chain()
    test_text = """LangChain 专注于构建称为链的步骤序列，而 LangGraph 更进一步，
    通过添加内存、分支和反馈回路，使您的 AI 更加智能和灵活。
    LCEL（LangChain Expression Language）让构建这些复杂流程变得简单直观。"""

    result = summarizer.invoke({"text": test_text})
    print(f"原文：{test_text}")
    print(f"\n总结：{result}")

    # 测试润色功能
    print("\n\n2. 文本润色")
    print("-" * 60)
    polisher = create_polishing_chain()
    result = polisher.invoke({"text": test_text})
    print(f"润色结果：{result}")
