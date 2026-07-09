"""本地 PPTX 文件摄入。

使用 python-pptx 解析 PowerPoint 演示文稿。
"""
from pathlib import Path
from typing import List
from langchain_core.documents import Document


def load_pptx(path: str) -> List[Document]:
    """加载 PPTX 文件为 Document 列表。

    每张幻灯片生成一个 Document，包含：
    - page_content: 幻灯片中的文本内容
    - metadata: source（文件路径）、page（幻灯片编号，从1开始）、modality（text）
    """
    from pptx import Presentation

    p = Path(path)
    prs = Presentation(p)

    docs = []
    for slide_idx, slide in enumerate(prs.slides, start=1):
        # 提取幻灯片中的所有文本
        text_parts = []
        for shape in slide.shapes:
            if hasattr(shape, "text") and shape.text.strip():
                text_parts.append(shape.text.strip())

        # 也可以提取备注
        notes_text = ""
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
            notes_text = slide.notes_slide.notes_text_frame.text.strip()

        full_text = "\n".join(text_parts)
        if notes_text:
            full_text += f"\n\n【备注】\n{notes_text}"

        if full_text.strip():
            doc = Document(
                page_content=full_text,
                metadata={
                    "source": str(p),
                    "page": slide_idx,
                    "modality": "text",
                    "file_type": "pptx",
                }
            )
            docs.append(doc)

    return docs
