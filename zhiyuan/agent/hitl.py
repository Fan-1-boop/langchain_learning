"""写操作的人工审批闸门。

在工具内部调用 confirm_write() 触发 LangGraph interrupt，暂停 Agent；
外部（app.py）检测到中断后读取审批意图，用 Command(resume={"approved": bool}) 恢复。

注意：HITL 与"是否 MCP"无关，挂在写操作上即可；读操作（检索）不触发。
"""
from langgraph.types import interrupt


def confirm_write(message: str) -> bool:
    """在工具内部触发人工审批中断。

    用法（在写工具里）：
        if not confirm_write(f"确认把 {path} 加入知识库？"):
            return "用户取消了入库。"
        ... # 真正执行写操作
    """
    approval = interrupt({"message": message})  # 暂停，等待 Command(resume=...) 恢复
    return approval.get("approved", False)
