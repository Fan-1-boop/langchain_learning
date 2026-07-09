"""智能文本切分器 - 根据文档特性自动调整参数。

提供三种模式：
- "fast"：快速模式，大块，少overlap（适合大文档，优先速度）
- "balanced"：平衡模式（默认）
- "fine"：精细模式，小块，多overlap（适合小文档，优先质量）
"""
from enum import Enum
from pathlib import Path
from typing import Optional, Tuple

from langchain_text_splitters import RecursiveCharacterTextSplitter


class SplitterMode(Enum):
    """切分模式。"""
    FAST = "fast"        # 快速：大块，少overlap
    BALANCED = "balanced"  # 平衡：默认
    FINE = "fine"        # 精细：小块，多overlap


# 不同模式的参数
MODE_SETTINGS = {
    SplitterMode.FAST: {
        "chunk_size": 3000,
        "chunk_overlap": 200,
        "description": "快速模式（大块3000，overlap200）"
    },
    SplitterMode.BALANCED: {
        "chunk_size": 1500,
        "chunk_overlap": 200,
        "description": "平衡模式（块1500，overlap200）"
    },
    SplitterMode.FINE: {
        "chunk_size": 800,
        "chunk_overlap": 150,
        "description": "精细模式（小块800，overlap150）"
    },
}


def estimate_mode_by_size(file_size_bytes: int) -> SplitterMode:
    """根据文件大小估算合适的模式。

    Args:
        file_size_bytes: 文件大小（字节）

    Returns:
        推荐的切分模式
    """
    if file_size_bytes > 10 * 1024 * 1024:  # > 10MB
        return SplitterMode.FAST
    elif file_size_bytes < 1 * 1024 * 1024:  # < 1MB
        return SplitterMode.FINE
    else:
        return SplitterMode.BALANCED


def estimate_mode_by_page_count(page_count: int) -> SplitterMode:
    """根据PDF页数估算合适的模式。

    Args:
        page_count: PDF页数

    Returns:
        推荐的切分模式
    """
    if page_count > 100:
        return SplitterMode.FAST
    elif page_count < 20:
        return SplitterMode.FINE
    else:
        return SplitterMode.BALANCED


def get_splitter_settings(
    mode: Optional[SplitterMode] = None,
    file_path: Optional[Path] = None,
    page_count: Optional[int] = None,
    force_chunk_size: Optional[int] = None,
    force_chunk_overlap: Optional[int] = None,
) -> Tuple[int, int, str]:
    """获取切分器参数。

    优先级：
    1. force_chunk_size / force_chunk_overlap（强制指定）
    2. mode（指定模式）
    3. page_count（根据页数估算）
    4. file_path（根据文件大小估算）
    5. 默认 BALANCED

    Args:
        mode: 切分模式
        file_path: 文件路径（用于自动估算）
        page_count: PDF页数（用于自动估算）
        force_chunk_size: 强制指定chunk_size
        force_chunk_overlap: 强制指定chunk_overlap

    Returns:
        (chunk_size, chunk_overlap, description)
    """
    # 1. 强制指定
    if force_chunk_size is not None:
        overlap = force_chunk_overlap if force_chunk_overlap is not None else min(200, force_chunk_size // 4)
        return force_chunk_size, overlap, f"自定义模式（块{force_chunk_size}，overlap{overlap}）"

    # 2. 指定模式
    if mode is not None:
        settings = MODE_SETTINGS[mode]
        return settings["chunk_size"], settings["chunk_overlap"], settings["description"]

    # 3. 根据页数估算
    if page_count is not None:
        mode = estimate_mode_by_page_count(page_count)
        settings = MODE_SETTINGS[mode]
        return settings["chunk_size"], settings["chunk_overlap"], f"{settings['description']}（根据{page_count}页估算）"

    # 4. 根据文件大小估算
    if file_path is not None and file_path.exists():
        size = file_path.stat().st_size
        mode = estimate_mode_by_size(size)
        settings = MODE_SETTINGS[mode]
        size_mb = size / 1024 / 1024
        return settings["chunk_size"], settings["chunk_overlap"], f"{settings['description']}（根据{size_mb:.1f}MB估算）"

    # 5. 默认
    settings = MODE_SETTINGS[SplitterMode.BALANCED]
    return settings["chunk_size"], settings["chunk_overlap"], settings["description"]


def make_smart_splitter(
    mode: Optional[SplitterMode] = None,
    file_path: Optional[Path] = None,
    page_count: Optional[int] = None,
    force_chunk_size: Optional[int] = None,
    force_chunk_overlap: Optional[int] = None,
) -> Tuple[RecursiveCharacterTextSplitter, str]:
    """创建智能切分器。

    参数说明见 get_splitter_settings。

    Returns:
        (splitter, description)
    """
    chunk_size, chunk_overlap, description = get_splitter_settings(
        mode=mode,
        file_path=file_path,
        page_count=page_count,
        force_chunk_size=force_chunk_size,
        force_chunk_overlap=force_chunk_overlap,
    )

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", "。", "！", "？", "；", "，", " ", ""],
    )

    return splitter, description
