"""Search Orchestrator 测试脚本"""
from __future__ import annotations

import sys
from pathlib import Path

# 添加项目根目录到路径
PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))


def test_basic_import():
    """测试基本导入"""
    print("测试 1: 基本导入...")
    try:
        from search_orchestrator import (
            SearchOrchestrator,
            SearchOrchestratorConfig,
            Evidence,
            VerifiedClaim,
            Citation,
            SearchResponse,
        )
        print("  ✓ 导入成功")
        return True
    except Exception as e:
        print(f"  ✗ 导入失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_config():
    """测试配置加载"""
    print("\n测试 2: 配置加载...")
    try:
        from search_orchestrator import SearchOrchestratorConfig
        config = SearchOrchestratorConfig.from_env()
        print(f"  ✓ 配置加载成功")
        print(f"    - Tavily API key: {'已配置' if config.tavily_api_key else '未配置'}")
        print(f"    - Cohere API key: {'已配置' if config.cohere_api_key else '未配置'}")
        print(f"    - Firecrawl API key: {'已配置' if config.firecrawl_api_key else '未配置'}")
        return True
    except Exception as e:
        print(f"  ✗ 配置加载失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_orchestrator_init():
    """测试 Orchestrator 初始化"""
    print("\n测试 3: Orchestrator 初始化...")
    try:
        from search_orchestrator import SearchOrchestrator
        orchestrator = SearchOrchestrator()
        print("  ✓ Orchestrator 初始化成功")
        return True
    except Exception as e:
        print(f"  ✗ Orchestrator 初始化失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_backward_compatibility():
    """测试向后兼容性"""
    print("\n测试 4: 向后兼容性 (search_web)...")
    try:
        from mcp_tools.search_core import search_web
        # 测试一下，但不实际执行网络请求（可选）
        print("  ✓ search_web 函数存在")
        return True
    except Exception as e:
        print(f"  ✗ 向后兼容性测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """主测试函数"""
    print("=" * 60)
    print("Search Orchestrator 测试")
    print("=" * 60)

    results = []
    results.append(("基本导入", test_basic_import()))
    results.append(("配置加载", test_config()))
    results.append(("Orchestrator 初始化", test_orchestrator_init()))
    results.append(("向后兼容性", test_backward_compatibility()))

    print("\n" + "=" * 60)
    print("测试结果汇总")
    print("=" * 60)
    for name, result in results:
        status = "✓ 通过" if result else "✗ 失败"
        print(f"{name}: {status}")

    all_passed = all(r[1] for r in results)
    print("\n" + ("所有测试通过！" if all_passed else "部分测试失败，请检查。"))
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
