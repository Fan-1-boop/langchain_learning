"""中文友好的文本切分器。"""
from langchain_text_splitters import RecursiveCharacterTextSplitter


def make_splitter(chunk_size: int = 1500, chunk_overlap: int = 200):
    """教材类中文文档切分参数。

    chunk_size 可调：
        - 太小：上下文不完整；
        - 太大：检索不精准、token 成本高。
    """
    return RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", "。", "！", "？", "；", "，", " ", ""],
    )
