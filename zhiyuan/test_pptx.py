"""测试 PPTX 文件加载功能。"""
import sys
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent))

from ingest.pptx_loader import load_pptx


def test_pptx_loader(pptx_path: str):
    """测试加载 PPTX 文件。"""
    print(f"正在测试加载 PPTX 文件: {pptx_path}")
    print("-" * 60)

    try:
        docs = load_pptx(pptx_path)
        print(f"✅ 成功加载！共 {len(docs)} 张幻灯片。")
        print("-" * 60)

        # 显示前几张幻灯片的内容预览
        for i, doc in enumerate(docs[:3], 1):
            print(f"\n【幻灯片 {doc.metadata.get('page', i)}】")
            # 只显示前 200 个字符
            preview = doc.page_content[:200]
            if len(doc.page_content) > 200:
                preview += "..."
            print(preview)
            print(f"Metadata: {doc.metadata}")

        if len(docs) > 3:
            print(f"\n... (还有 {len(docs) - 3} 张幻灯片)")

        return True

    except ImportError as e:
        print(f"❌ 缺少依赖: {e}")
        print("请先运行: pip install python-pptx")
        return False
    except Exception as e:
        print(f"❌ 加载失败: {type(e).__name__}: {e}")
        return False


if __name__ == "__main__":
    if len(sys.argv) > 1:
        test_pptx_loader(sys.argv[1])
    else:
        print("用法: python test_pptx.py <pptx文件路径>")
        print("\n示例:")
        print('  python test_pptx.py "E:\\path\\to\\your\\presentation.pptx"')
