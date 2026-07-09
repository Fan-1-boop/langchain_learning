"""页面图像落盘管理。

多模态入库时：把 pypdfium2 渲染出的页图存到 assets/pages/，Chroma metadata 只存路径；
生成时再读为 base64 喂给视觉 LLM（避免 metadata 体积超限）。
"""
import base64
from pathlib import Path

from config import PAGES_DIR


def page_image_path(source: str, page: int) -> Path:
    """某来源某页的图像存储路径。"""
    stem = Path(source).stem
    PAGES_DIR.mkdir(parents=True, exist_ok=True)
    return PAGES_DIR / f"{stem}_p{page:04d}.png"


def save_page_image(pil_image, source: str, page: int) -> str:
    """保存 PIL Image 到磁盘，返回路径字符串。"""
    path = page_image_path(source, page)
    pil_image.save(str(path), format="PNG")
    return str(path)


def load_image_as_base64(image_path: str) -> str:
    """读取图像为 base64（生成时喂给视觉 LLM 用）。"""
    with open(image_path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")
