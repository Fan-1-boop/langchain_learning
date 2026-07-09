"""知源 · 入口：CLI 多模态交互主循环（含联网兜底与 HITL 审批）。

运行：cd zhiyuan && python app.py

流程：
1. 普通问答走确定性流程：知识库优先，未命中则联网搜索；
2. 联网答案先展示，再询问是否把整理结果存入知识库；
3. 显式知识库管理命令仍走 Agent 工具，删除来源保留 HITL 审批。
"""
import asyncio
from langchain.messages import HumanMessage
from langgraph.types import Command

from config import ensure_dirs
from agent.main_agent import build_agent
from qa.pipeline import AnswerOrchestrator

THREAD_ID = "local-user"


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
        ans = input("是否批准该操作？(y/n): ").strip().lower()
        approved = ans in ("y", "yes")
        await agent.ainvoke(Command(resume={"approved": approved}), config=config)
    return handled


def is_kb_management_command(user_input: str) -> bool:
    """判断是否应交给 Agent 的知识库管理工具处理。"""
    add_markers = (
        "加入知识库",
        "添加到知识库",
        "保存到知识库",
        "存入知识库",
        "加入我的知识库",
        "入库",
    )
    delete_markers = (
        "从知识库删除",
        "从知识库移除",
        "删除来源",
        "删除这个来源",
        "移出知识库",
    )
    return any(marker in user_input for marker in add_markers + delete_markers)


async def run_agent_command(agent, config, user_input: str) -> str:
    """Run the legacy Agent path for explicit KB management commands."""
    await agent.ainvoke({"messages": [HumanMessage(content=user_input)]}, config=config)
    await handle_interrupts(agent, config)

    state = agent.get_state(config)
    msgs = state.values.get("messages", [])
    return msgs[-1].content if msgs else ""


def maybe_save_web_answer(orchestrator: AnswerOrchestrator, result) -> None:
    """Ask for approval before saving a web-search answer candidate."""
    if not result.save_candidate:
        return

    ans = input("是否将本次联网整理结果存入知识库？(y/n): ").strip().lower()
    if ans not in ("y", "yes"):
        print("已跳过保存。\n")
        return

    message = orchestrator.save_candidate(result.save_candidate)
    print(f"{message}\n")


async def main():
    ensure_dirs()
    print("=== 知源 · 多模态知识问答系统 ===")
    print("正在初始化问答流程 ...")
    orchestrator = AnswerOrchestrator()
    agent = build_agent(extra_tools=[])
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

        if is_kb_management_command(user_input):
            reply = await run_agent_command(agent, config, user_input)
            if reply:
                print(f"\n知源：{reply}\n")
            continue

        result = orchestrator.answer(user_input)
        print(f"\n知源：{result.answer}\n")
        maybe_save_web_answer(orchestrator, result)


if __name__ == "__main__":
    asyncio.run(main())
