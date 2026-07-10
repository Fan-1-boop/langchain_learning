"""ZhiYuan Web Backend - FastAPI entry point."""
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

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins for development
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
        host="0.0.0.0",
        port=8001,
        reload=True,
    )
