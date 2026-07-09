"""Chroma 持久化向量库（文 + 图同库）。

文本块和页面图像向量都进同一个 collection，因 embedding 同源（doubao-embedding-vision）
即天然支持跨模态检索。图像向量化打通后，ingest 把图像也写入此处即可生效。
"""
try:
    from langchain_chroma import Chroma
except ImportError:
    from langchain_community.vectorstores import Chroma

from kb.embeddings import ArkMultimodalEmbeddings
from config import VECTOR_DIR, COLLECTION_NAME


def get_vectorstore() -> Chroma:
    """获取/创建 Chroma 持久库实例（单 collection，跨次启动复用）。"""
    return Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=ArkMultimodalEmbeddings(),
        persist_directory=str(VECTOR_DIR),
    )


def reset_vectorstore() -> None:
    """清空知识库（慎用，HITL 工具会调用）。"""
    vs = get_vectorstore()
    # Chroma 的 delete by where：删除该 collection 下全部文档
    try:
        vs.delete_collection()
    except Exception:
        pass
