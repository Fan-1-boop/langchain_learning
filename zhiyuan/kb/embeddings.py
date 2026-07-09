"""多模态 Embedding：doubao-embedding-vision（文 + 图同一向量空间）。

工程项：
- 文本向量化：走 OpenAI 兼容接口。
- 图像向量化：走火山方舟 /embeddings/multimodal 接口。
"""
from __future__ import annotations

import base64
import mimetypes
from pathlib import Path
from typing import List, Union, Optional

import requests
from langchain_core.embeddings import Embeddings
from langchain_openai import OpenAIEmbeddings

from config import ARK_API_KEY, ARK_BASE_URL, ARK_EMBEDDING_MODEL


class ArkMultimodalEmbeddings(Embeddings):
    """豆包 doubao-embedding-vision 多模态向量化统一封装。

    - embed_documents / embed_query：文本向量化，可直接用于 LangChain 文本向量库。
    - embed_image：图像向量化，兼容 Chroma.add_images(uris=...)。
    - embed_one_image：单张图片向量化，便于手动调用。
    """

    def __init__(self):
        # 文本路径：继续使用 LangChain 的 OpenAIEmbeddings
        self._text = OpenAIEmbeddings(
            model=ARK_EMBEDDING_MODEL,
            api_key=ARK_API_KEY,
            base_url=ARK_BASE_URL,
            check_embedding_ctx_length=False,
            chunk_size=10,
            max_retries=10,
        )

        # 图片路径：多模态 embedding endpoint
        self._multimodal_url = f"{ARK_BASE_URL.rstrip('/')}/embeddings/multimodal"

    # ── 文本向量化 ──────────────────────────────────────
    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        return self._text.embed_documents(texts)

    def embed_query(self, text: str) -> List[float]:
        return self._text.embed_query(text)

    # ── 图像向量化：Chroma.add_images 兼容接口 ─────────────
    def embed_image(self, uris: List[str]) -> List[List[float]]:
        """批量图片向量化。

        这个签名是为了兼容 LangChain / Chroma 的 add_images：
            vectorstore.add_images(uris=[...])

        参数：
            uris: 图片路径、图片 URL、data:image/...;base64,... 字符串列表

        返回：
            List[List[float]]
        """
        return [self.embed_one_image(uri) for uri in uris]

    def embed_one_image(
        self,
        image: Union[str, bytes],
        mime_type: Optional[str] = None,
    ) -> List[float]:
        """单张图片向量化。

        参数 image 支持：
        1. 本地图片路径，例如 "images/a.png"
        2. 远程图片 URL，例如 "https://xxx/a.jpg"
        3. data URL，例如 "data:image/png;base64,..."
        4. 原始图片 bytes
        5. 纯 base64 字符串

        返回：
            List[float]
        """
        image_url = self._to_image_url(image, mime_type=mime_type)

        input_item = {
            "type": "image_url",
            "image_url": {
                "url": image_url
            }
        }

        return self._embed_multimodal([input_item])

    # ── 内部工具方法 ─────────────────────────────────────
    def _embed_multimodal(self, input_items: list) -> List[float]:
        payload = {
            "model": ARK_EMBEDDING_MODEL,
            "encoding_format": "float",
            "input": input_items,
        }

        headers = {
            "Authorization": f"Bearer {ARK_API_KEY}",
            "Content-Type": "application/json",
        }

        resp = requests.post(
            self._multimodal_url,
            headers=headers,
            json=payload,
            timeout=60,
        )

        if not resp.ok:
            raise RuntimeError(
                f"火山方舟多模态 embedding 调用失败："
                f"status={resp.status_code}, body={resp.text}"
            )

        data = resp.json()

        # 常规 OpenAI 风格返回：
        # {
        #   "data": [
        #       {"embedding": [...]}
        #   ]
        # }
        try:
            return data["data"][0]["embedding"]
        except Exception as exc:
            raise RuntimeError(f"无法解析 embedding 返回结果：{data}") from exc

    def _to_image_url(
        self,
        image: Union[str, bytes],
        mime_type: Optional[str] = None,
    ) -> str:
        """把路径 / URL / base64 / bytes 统一转成 image_url 可接受格式。"""

        # 1. bytes：优先按原始图片 bytes 处理
        if isinstance(image, bytes):
            mime = mime_type or "image/png"
            b64 = base64.b64encode(image).decode("utf-8")
            return f"data:{mime};base64,{b64}"

        if not isinstance(image, str):
            raise TypeError(f"image 只支持 str 或 bytes，当前类型：{type(image)}")

        s = image.strip()

        # 2. 已经是 data URL
        if s.startswith("data:image/"):
            return s

        # 3. 远程 URL
        if s.startswith("http://") or s.startswith("https://"):
            return s

        # 4. 本地文件路径
        path = Path(s)
        if path.exists() and path.is_file():
            guessed_mime, _ = mimetypes.guess_type(str(path))
            mime = mime_type or guessed_mime or "image/png"

            with path.open("rb") as f:
                b64 = base64.b64encode(f.read()).decode("utf-8")

            return f"data:{mime};base64,{b64}"

        # 5. 否则按纯 base64 字符串处理
        # 注意：这种情况下无法可靠判断图片格式，所以默认 image/png。
        mime = mime_type or "image/png"
        return f"data:{mime};base64,{s}"