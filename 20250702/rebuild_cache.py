"""重建 OCR 缓存（用修复后的逻辑重新 OCR 全部 460 页）"""
from QA_helper import load_documents_with_cache, FILE_PATH

docs = load_documents_with_cache(FILE_PATH)
print(f"\n重建完成，共 {len(docs)} 页有效内容")

# 健全性检查：关键词命中
kws = ["根轨迹", "系统", "开环", "闭环", "传递函数", "稳定性", "控制", "反馈", "增益"]
print("\n=== 关键词命中页数 ===")
for kw in kws:
    hits = sum(1 for d in docs if kw in d.page_content)
    print(f"  {kw}: {hits} 页")

# 长度分布
lens = [len(d.page_content) for d in docs]
print(f"\n长度: min={min(lens)}, max={max(lens)}, avg={sum(lens)//len(lens)}")
