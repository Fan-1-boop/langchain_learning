"""ZhiYuan Web Backend - FastAPI entry point."""
import os
import sys
from pathlib import Path

# Add parent directory to path
web_backend_dir = Path(__file__).parent
zhiyuan_root = web_backend_dir.parent.parent
sys.path.insert(0, str(zhiyuan_root))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api import router as api_router

# Create FastAPI app
app = FastAPI(
    title="知源 (ZhiYuan) Web API",
    description="多源融合多模态知识问答系统 Web 后端",
    version="1.0.0",
)

# Add CORS middleware: 默认只允许本地前端来源，可用环境变量覆盖（逗号分隔）
_origins = os.getenv(
    "ZHIYUAN_CORS_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173",
)
ALLOWED_ORIGINS = [o.strip() for o in _origins.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API router
app.include_router(api_router)


@app.get("/")
async def root():
    """Root endpoint with welcome message."""
    return {
        "message": "知源 (ZhiYuan) Web API",
        "version": "1.0.0",
        "docs": "/docs",
    }


if __name__ == "__main__":
    import uvicorn
    print("启动知源 Web 后端服务...")
    uvicorn.run(
        f"{__name__}:app",
        host="127.0.0.1",
        port=8001,
        reload=True,
    )
