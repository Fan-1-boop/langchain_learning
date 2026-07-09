"""多模态 RAG 链。

实现：
    - 纯文本路径（DeepSeek）：无图像时的快速路径
    - 多模态路径（doubao-seed-2.0-lite）：有图像时走视觉 LLM
"""
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough, RunnableBranch
from langchain_core.messages import HumanMessage
from langchain.chat_models import init_chat_model

from kb.retriever import get_retriever
from kb.image_store import load_image_as_base64
from config import (
    DEEPSEEK_API_KEY, DEEPSEEK_BASE_URL, DEEPSEEK_MODEL,
    ARK_API_KEY, ARK_BASE_URL, ARK_GEN_MODEL,
    Settings
)


def format_docs(docs) -> str:
    """把检索到的文档格式化进 prompt，带页码与模态溯源。"""
    parts = []
    for idx, doc in enumerate(docs, 1):
        page = doc.metadata.get("page", "未知页")
        source = doc.metadata.get("source", "")
        modality = doc.metadata.get("modality", "text")
        parts.append(
            f"【片段 {idx}｜第 {page} 页｜{modality}｜来源：{source}】\n{doc.page_content}"
        )
    return "\n\n".join(parts)


def format_multimodal_input(data: dict) -> list:
    """构造多模态消息：文本片段 + 图像（如果有）。

    输入 data 结构: {"question": str, "docs": list[Document]}
    返回: [HumanMessage]，适合喂给视觉 LLM
    """
    docs = data["docs"]
    question = data["question"]

    # 1. 文本部分
    context_text = format_docs(docs)
    text_content = f"""{MULTIMODAL_TEMPLATE.format(context=context_text, question=question)}"""

    # 2. 收集所有图像
    content_blocks = [{"type": "text", "text": text_content}]

    for doc in docs:
        if doc.metadata.get("modality") == "image":
            image_path = doc.metadata.get("image_path")
            if image_path:
                try:
                    b64 = load_image_as_base64(image_path)
                    content_blocks.append({
                        "type": "image_url",
                        "image_url": {"url": f"data:image/png;base64,{b64}"}
                    })
                except Exception as e:
                    # 图像加载失败时跳过，不影响整体生成
                    pass

    return [HumanMessage(content=content_blocks)]


def has_image_context(data: dict) -> bool:
    """是否检索到图像类文档（决定是否走视觉 LLM 路由）。"""
    return any(d.metadata.get("modality") == "image" for d in data["docs"])


# ── Prompt 模板 ──────────────────────────────────────────────────────

TEXT_TEMPLATE = """你是一个专业的文档问答助手。请严格根据【文档内容】回答用户问题。

要求：
1. 文档中没有相关信息时，直接回答："抱歉，文档中没有相关信息。"
2. 不要编造文档中没有的内容。
3. 能回答时给出清晰、分点的解释，并标注依据来自第几页。
4. OCR 文本有明显错别字时，在不改变原意前提下合理修正。

【文档内容】
{context}

【用户问题】
{question}

请给出回答：
""".strip()

MULTIMODAL_TEMPLATE = """你是一个专业的文档问答助手。请严格根据提供的【文档内容】和【页面图像】回答用户问题。

要求：
1. 文档和图像中没有相关信息时，直接回答："抱歉，文档中没有相关信息。"
2. 不要编造文档和图像中没有的内容。
3. 能回答时给出清晰、分点的解释，并标注依据来自第几页。
4. 结合文本和图像信息综合回答，图像中的图表、流程图等要详细描述。
5. OCR 文本有明显错别字时，在不改变原意前提下合理修正。

【文档内容】
{context}

【用户问题】
{question}

请给出回答：
""".strip()


# ── 链构建函数 ──────────────────────────────────────────────────────

def _get_text_llm():
    """纯文本生成 LLM（DeepSeek）。"""
    return init_chat_model(
        model=DEEPSEEK_MODEL,
        api_key=DEEPSEEK_API_KEY,
        base_url=DEEPSEEK_BASE_URL,
        model_provider="openai",
        temperature=0,
    )


def _get_multimodal_llm():
    """多模态生成 LLM（doubao-seed-2.0-lite）。"""
    return init_chat_model(
        model=ARK_GEN_MODEL,
        api_key=ARK_API_KEY,
        base_url=ARK_BASE_URL,
        model_provider="openai",
        temperature=0,
    )


def build_rag_chain():
    """构建（向后兼容的）RAG 链：自动路由文本/多模态路径。"""
    settings = Settings()
    retriever = get_retriever()

    # 先检索，再路由
    retrieve_chain = {
        "docs": retriever,
        "question": RunnablePassthrough()
    }

    if not settings.use_vision_gen:
        # 强制纯文本路径的情况
        llm = _get_text_llm()
        prompt = ChatPromptTemplate.from_template(TEXT_TEMPLATE)
        return (
            retrieve_chain
            | {"context": lambda x: format_docs(x["docs"]), "question": lambda x: x["question"]}
            | prompt
            | llm
            | StrOutputParser()
        )

    # ── 分支 1：纯文本路径 ──
    text_branch = (
        {"context": lambda x: format_docs(x["docs"]), "question": lambda x: x["question"]}
        | ChatPromptTemplate.from_template(TEXT_TEMPLATE)
        | _get_text_llm()
        | StrOutputParser()
    )

    # ── 分支 2：多模态路径 ──
    multimodal_branch = (
        format_multimodal_input
        | _get_multimodal_llm()
        | StrOutputParser()
    )

    # ── 路由 ──
    router = RunnableBranch(
        (lambda x: has_image_context(x), multimodal_branch),
        text_branch  # 默认路径
    )

    return retrieve_chain | router


# 保持向后兼容的别名
build_multimodal_rag_chain = build_rag_chain
