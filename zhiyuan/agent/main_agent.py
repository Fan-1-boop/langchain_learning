"""主 Agent：create_agent + Checkpointer + 工具。

- 默认挂进程内工具（RAG 检索 + KB 管理）。
- extra_tools 可选挂 MCP 联网搜索工具（由 mcp_tools.mcp_client 提供）。
- 生成模型默认 DeepSeek 纯文本路径；TODO：图像上下文时切 doubao-seed-2.0-lite。
"""
from langchain.agents import create_agent
from langchain.chat_models import init_chat_model
from langgraph.checkpoint.memory import InMemorySaver

from agent.tools import get_tools
from config import (
    DEEPSEEK_API_KEY, DEEPSEEK_BASE_URL, DEEPSEEK_MODEL,
    ARK_API_KEY, ARK_BASE_URL, ARK_GEN_MODEL,
)

SYSTEM_PROMPT = """你是「知源」，一个多模态知识问答助手。

能力与规则：
1. 优先用 rag_search 工具从知识库检索回答；知识库没有相关信息时诚实说明，不要编造。
2. 知识库答不上、且问题需要外部信息时，用联网搜索工具补充（若已加载）。
3. 用户明确要求把某个来源加入知识库 / 删除来源时，才调用对应工具。
   - kb_add_source：不需要审批，直接执行
   - kb_delete_source：需要人工审批确认
   ⚠️ 重要：不要主动添加用户没有明确指定的其他来源或URL！
   ⚠️ 重要：每个用户请求只调用一次 kb_add_source 或 kb_delete_source，不要重复调用同一个工具！
   📝 添加文档时可指定切分模式（可选）：
     - "fast"：快速模式（大块，适合 >10MB 或 >100 页的大文档）
     - "balanced"：平衡模式（默认，适合 1-10MB 或 20-100 页）
     - "fine"：精细模式（小块，适合 <1MB 或 <20 页的小文档）
     不指定则自动根据文件大小/页数估算
4. 工具返回成功后，直接向用户报告结果，不要再调用任何工具。
5. 知识库支持的文件格式：.pdf, .pptx, .md, .txt, 在线 URL。
6. 回答尽量分点、清晰，能标注来源页码就标注。
"""


def build_model(use_vision: bool = False):
    """构建生成模型。

    use_vision=False（默认）：DeepSeek 纯文本路径（成本低）。
    use_vision=True：doubao-seed-2.0-lite 视觉模型（图像上下文时用，TODO 路由接入）。
    """
    if use_vision:
        return init_chat_model(
            model=ARK_GEN_MODEL,
            api_key=ARK_API_KEY,
            base_url=ARK_BASE_URL,
            model_provider="openai",
            temperature=0,
        )
    return init_chat_model(
        model=DEEPSEEK_MODEL,
        api_key=DEEPSEEK_API_KEY,
        base_url=DEEPSEEK_BASE_URL,
        model_provider="openai",
        temperature=0,
    )


def build_agent(extra_tools=None):
    """构建主 Agent。

    Args:
        extra_tools: 可选的额外工具（如 MCP 联网搜索工具）。
    """
    tools = get_tools()
    if extra_tools:
        tools = tools + list(extra_tools)

    checkpointer = InMemorySaver()  # TODO: 多用户/持久化可换 SqliteSaver/PostgresSaver
    return create_agent(
        model=build_model(use_vision=False),
        tools=tools,
        system_prompt=SYSTEM_PROMPT,
        checkpointer=checkpointer,
    )
