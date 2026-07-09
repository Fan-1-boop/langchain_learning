"""本地 md/txt 笔记摄入。"""
from langchain_community.document_loaders import TextLoader
from langchain_core.documents import Document


def load_text(path: str, encoding: str = "utf-8") -> list[Document]:
    """加载本地文本文件为 Document 列表。"""
    return TextLoader(path, encoding=encoding).load()
