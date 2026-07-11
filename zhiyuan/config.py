"""全局配置：模型 / Embedding / 路径集中管理。

设计原则：
- 所有 API Key、模型名、base_url 在此集中，便于切换 provider。
- 火山方舟（豆包）统一走方舟 Coding Plan 端点 /api/coding/v3；
- DeepSeek 走官方 /v1。
"""
import os
from pathlib import Path
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()

# ── 路径 ─────────────────────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).parent
ASSETS_DIR = PROJECT_ROOT / "assets"
PAGES_DIR = ASSETS_DIR / "pages"           # 页面图像落盘（多模态入库用）
OCR_CACHE_DIR = ASSETS_DIR / "ocr_cache"   # OCR 结果缓存
VECTOR_DIR = PROJECT_ROOT / "vector_db"    # Chroma 持久化目录

# ── DeepSeek（纯文本轻量生成路径）──────────────────────────────────
DEEPSEEK_API_KEY = os.getenv("api_key", "")
DEEPSEEK_BASE_URL = "https://ark.cn-beijing.volces.com/api/coding/v3"
DEEPSEEK_MODEL = "deepseek-v4-flash"

# ── 火山方舟豆包（多模态生成 + 多模态 Embedding）──────────────────
# 走 /api/coding/v3（方舟 Coding Plan 套餐），生成与向量化共用一个 key。
ARK_API_KEY = os.getenv("api_key", "")
ARK_BASE_URL = "https://ark.cn-beijing.volces.com/api/coding/v3"
ARK_GEN_MODEL = "doubao-seed-2.0-lite"          # 多模态生成
ARK_EMBEDDING_MODEL = "doubao-embedding-vision"  # 多模态向量化（文+图同一空间）

# ── 向量库 ───────────────────────────────────────────────────────────
COLLECTION_NAME = "zhiyuan_kb"

# ── Search Orchestrator ───────────────────────────────────────────────
TAVILY_API_KEY = os.getenv("tavily-api", "")
COHERE_API_KEY = os.getenv("cohere-api", "")
FIRECRAWL_API_KEY = os.getenv("firecrawl-api", "")


@dataclass
class Settings:
    """运行期开关：生成模型选择、Embedding 后端选择。

    - use_vision_gen=True：涉及图像时切 doubao-seed-2.0-lite 视觉模型（TODO 路由）。
    - embedding_backend：'ark' 走豆包；'huggingface' 走本地（离线兜底）。
    """
    use_vision_gen: bool = True
    embedding_backend: str = "ark"
    retrieval_k: int = 8
    min_relevance_score: float = 0.2
    search_max_results: int = 6
    save_web_answers_default: bool = False


def ensure_dirs() -> None:
    """创建运行所需的目录。app 启动时调用。"""
    for d in (ASSETS_DIR, PAGES_DIR, OCR_CACHE_DIR, VECTOR_DIR):
        d.mkdir(parents=True, exist_ok=True)
