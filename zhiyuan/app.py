"""知源 · 入口：CLI 多模态交互主循环（含 HITL 审批循环）。

运行：cd zhiyuan && python app.py

流程：
1. 启动时尝试加载 MCP 联网搜索工具（search_server 未启动则跳过）；
2. 构建主 Agent（create_agent + Checkpointer，按 thread_id 隔离记忆）；
3. 循环读用户输入 -> Agent 推理 -> 若触发写操作 HITL 中断则提示审批并恢复 -> 打印回复。
"""
import asyncio
from langchain.messages import HumanMessage
from langgraph.types import Command

from config import ensure_dirs
from agent.main_agent import build_agent

THREAD_ID = "local-user"


async def maybe_load_mcp_tools():
    """尝试加载 MCP 联网搜索工具（search_server 未启动时跳过）。"""
    try:
        from mcp_tools.mcp_client import load_search_tools
        tools = await load_search_tools()
        print(f"  已加载 MCP 联网搜索工具 {len(tools)} 个")
        return tools
    except Exception as e:
        print(f"  （未加载 MCP 联网搜索工具：{type(e).__name__}: {e}）")
        return []


async def handle_interrupts(agent, config) -> bool:
    """处理 HITL 中断：提示用户审批并恢复。

    返回是否有中断被处理过。
    """
    handled = False
    while True:
        state = agent.get_state(config)
        interrupts = []
        for task in state.tasks:
            interrupts.extend(getattr(task, "interrupts", []) or [])
        if not interrupts:
            break

        handled = True
        for it in interrupts:
            payload = it.value if hasattr(it, "value") else it
            print(f"\n【需要人工审批】\n{payload}")
        ans = input("是否批准该写操作？(y/n): ").strip().lower()
        approved = ans in ("y", "yes")
        await agent.ainvoke(Command(resume={"approved": approved}), config=config)
    return handled


async def main():
    ensure_dirs()
    print("=== 知源 · 多模态知识问答系统 ===")
    print("正在初始化 Agent ...")
    extra_tools = await maybe_load_mcp_tools()
    agent = build_agent(extra_tools=extra_tools)
    config = {"configurable": {"thread_id": THREAD_ID}}
    print("初始化完成。输入问题开始问答；输入 q/quit/exit 退出。\n")

    while True:
        try:
            user_input = input("你：").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not user_input:
            continue
        if user_input.lower() in {"q", "quit", "exit"}:
            print("再见。")
            break

        await agent.ainvoke({"messages": [HumanMessage(content=user_input)]}, config=config)
        await handle_interrupts(agent, config)

        state = agent.get_state(config)
        msgs = state.values.get("messages", [])
        if msgs:
            print(f"\n知源：{msgs[-1].content}\n")


if __name__ == "__main__":
    asyncio.run(main())
