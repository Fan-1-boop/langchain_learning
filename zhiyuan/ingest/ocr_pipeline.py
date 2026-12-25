"""扫描版 PDF 的多模态摄入引擎。

移植自 resume_project 的 QA_helper.py，并适配本项目结构：
1. pypdf 抽文字 -> 不可用（乱码/水印/过短）则 pypdfium2 渲染页图 + RapidOCR；
2. 页图同时落盘（assets/pages/），供图像向量化入库（TODO，见 kb.embeddings）；
3. 水印过滤 + 乱码检测 + JSON 缓存，避免重复 OCR；
4. 每页 Document 带 page/source/modality 元数据，便于溯源。
"""
import gc
import json
from pathlib import Path
from typing import Any, List

from langchain_core.documents import Document

from config import OCR_CACHE_DIR
from kb.image_store import save_page_image

# ── 水印特征词（按实际文档增删）─────────────────────────────────────
WATERMARK_TOKENS = [
    "小悟空教育", "考研交流", "684415132", "购买辅导班",
    "淘宝搜索", "北航833", "26考研",
]


# ── 工具函数 ─────────────────────────────────────────────────────────
def normalize_rapidocr_result(result: Any) -> str:
    """兼容不同 RapidOCR 版本的返回格式。"""
    if result is None:
        return ""
    if hasattr(result, "txts"):
        txts = getattr(result, "txts", None)
        if txts:
            return "\n".join(str(t) for t in txts)
    lines = []
    try:
        for item in result:
            if isinstance(item, (list, tuple)) and len(item) >= 2:
                lines.append(str(item[1]))  # [box, text, score]
            elif isinstance(item, dict):
                text = item.get("text") or item.get("rec_text")
                if text:
                    lines.append(str(text))
    except TypeError:
        return str(result)
    return "\n".join(lines)


def ocr_pil_image(ocr, pil_image) -> str:
    """对 PIL Image 做 OCR。"""
    import numpy as np
    image = pil_image.convert("RGB")
    result, _ = ocr(np.array(image))
    return normalize_rapidocr_result(result)


def is_garbage_text(text: str) -> bool:
    """判断 pypdf 抽出的文字是否为乱码（含 \\x00 或不可见字符占比过高）。"""
    if not text:
        return True
    if "\x00" in text:
        return True
    bad = sum(1 for c in text if not (c.isprintable() or c in "\n\r\t "))
    return bad > len(text) * 0.3


def strip_watermark(text: str) -> str:
    """按行剔除水印行。OCR 也会读到可见水印，不清理会污染每页检索。"""
    if not text:
        return text
    kept = []
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        if any(tok in s for tok in WATERMARK_TOKENS):
            continue
        kept.append(line)
    return "\n".join(kept).strip()


# ── 核心：单页处理 ──────────────────────────────────────────────────
def _process_page(reader_page, pdfium_page, ocr, page_no: int, source: str,
                  min_text_chars: int = 30) -> Document | None:
    """处理单页：先抽文字，不行就 OCR；同时把页图落盘。"""
    try:
        raw = reader_page.extract_text() or ""
    except Exception:
        raw = ""

    text = strip_watermark(raw)
    need_ocr = is_garbage_text(raw) or len(text.strip()) < min_text_chars

    # 渲染页图：OCR 需要时必渲染；文字可读时也渲染一张备用（图增强检索 TODO 用）
    try:
        pil_image = pdfium_page.render(scale=2.0).to_pil()
        if need_ocr:
            text = strip_watermark(ocr_pil_image(ocr, pil_image))
        save_page_image(pil_image, source, page_no)  # 页图落盘，供图像向量化入库（TODO）
        del pil_image
    except Exception as e:
        if need_ocr:
            print(f"  第 {page_no} 页 OCR 失败：{e}")
            text = ""

    text = text.strip()
    if not text:
        return None
    return Document(
        page_content=text,
        metadata={"page": page_no, "source": source, "modality": "text"},
    )


def load_pdf_with_text_or_ocr(pdf_path: Path, min_text_chars: int = 30) -> List[Document]:
    """加载 PDF：文字优先，OCR 兜底，返回每页 Document。"""
    from pypdf import PdfReader
    import pypdfium2 as pdfium
    from rapidocr_onnxruntime import RapidOCR

    reader = PdfReader(str(pdf_path))
    pdf = pdfium.PdfDocument(str(pdf_path))
    ocr = RapidOCR()
    source = str(pdf_path)
    total = len(reader.pages)

    print(f"开始加载 PDF：{pdf_path}（共 {total} 页）")
    docs: List[Document] = []
    for i in range(total):
        page_no = i + 1
        page = None
        try:
            page = pdf[i]
            doc = _process_page(reader.pages[i], page, ocr, page_no, source, min_text_chars)
            if doc:
                docs.append(doc)
        finally:
            if page is not None:
                page.close()  # pypdfium2 页面是 ctypes 句柄，需 close
        if page_no % 10 == 0 or page_no == total:
            print(f"  已处理 {page_no}/{total} 页，有效 {len(docs)} 页", flush=True)
            gc.collect()

    print(f"PDF 加载完成：共 {len(docs)} 页有效内容")
    return docs


# ── 缓存 ────────────────────────────────────────────────────────────
def load_documents_with_cache(pdf_path: Path) -> List[Document]:
    """OCR 结果用 JSON 缓存（不使用 pickle，避免反序列化执行任意代码）。"""
    cache_path = OCR_CACHE_DIR / (Path(pdf_path).stem + "_ocr_cache.json")
    if cache_path.exists():
        print(f"发现 OCR 缓存，加载：{cache_path}")
        with open(cache_path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        docs = [
            Document(page_content=str(item.get("page_content", "")), metadata=dict(item.get("metadata", {})))
            for item in raw
        ]
        print(f"缓存加载完成，共 {len(docs)} 页")
        return docs

    docs = load_pdf_with_text_or_ocr(pdf_path)
    print(f"保存 OCR 缓存：{cache_path}")
    with open(cache_path, "w", encoding="utf-8") as f:
        json.dump(
            [{"page_content": d.page_content, "metadata": d.metadata} for d in docs],
            f,
            ensure_ascii=False,
        )
    return docs
