#!/usr/bin/env python3
"""启动知源 Web 后端服务。"""
import sys
from pathlib import Path

# 添加项目根目录到 Python 路径
zhiyuan_root = Path(__file__).parent.parent
sys.path.insert(0, str(zhiyuan_root))

import uvicorn

if __name__ == "__main__":
    print("=" * 50)
    print("知源 Web 后端启动中...")
    print("=" * 50)
    print()
    print("API 文档: http://localhost:8001/docs")
    print()

    uvicorn.run(
        "web.backend.main:app",
        host="127.0.0.1",  # 仅本机可访问，避免局域网/公网暴露无鉴权接口
        port=8001,
        reload=True,
    )
