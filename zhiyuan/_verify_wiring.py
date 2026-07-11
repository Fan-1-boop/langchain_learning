"""Verify the wiring: evidence -> generator, hybrid priority note, Cohere rerank. No network."""
import sys
from types import SimpleNamespace

sys.path.insert(0, ".")

from config import Settings
from qa.agentic_graph import AgenticRagGraph, HYBRID_PRIORITY_NOTE
from qa.types import Reference, WebSearchResult
from qa.answer_generator import VerifiedClaim


class FakeLlm:
    def __init__(self, response="答案。"):
        self.response = response
        self.prompts = []

    def invoke(self, prompt):
        self.prompts.append(prompt)
        return SimpleNamespace(content=self.response)


class FakeStore:
    def retrieve(self, query):
        return []


def scored_doc(text, source="doc.md", page=1):
    return SimpleNamespace(
        document=SimpleNamespace(page_content=text, metadata={"source": source, "page": page}),
        score=0.9,
    )


vclaim = VerifiedClaim(
    claim="RAG 结合检索与生成",
    evidence_ids=["e1"],
    verification_status="verified",
    confidence=0.9,
)
wsr = WebSearchResult(
    references=[Reference(title="NVIDIA RAG", url="https://www.nvidia.cn/rag", snippet="RAG 介绍")],
    verified_claims=[vclaim],
    conflicts=["来源 A 与来源 B 对 RAG 定义有分歧"],
    missing_info=["RAG 的具体性能基准数据"],
)

# --- web_search node unpacks WebSearchResult into state ---
graph = AgenticRagGraph(store=FakeStore(), search_fn=lambda q, n: wsr, llm=FakeLlm(), settings=Settings())
ws_state = graph.web_search({"question": "什么是rag"})
assert ws_state["web_verified_claims"] == [vclaim], "verified_claims not unpacked"
assert ws_state["web_conflicts"] == ["来源 A 与来源 B 对 RAG 定义有分歧"], "conflicts not unpacked"
assert ws_state["web_missing_info"] == ["RAG 的具体性能基准数据"], "missing_info not unpacked"
assert ws_state["web_references"] == wsr.references
print("[1] web_search unpacks WebSearchResult: OK")

# --- WEB: evidence reaches the prompt sent to the LLM ---
llm = FakeLlm("RAG 是检索增强生成 [1]。")
g_web = AgenticRagGraph(store=FakeStore(), search_fn=lambda q, n: wsr, llm=llm, settings=Settings())
full_state = {"question": "什么是rag", "retrieved_docs": [], **ws_state}
out = g_web.generate_web_answer(full_state)
p = llm.prompts[-1]
assert "RAG 结合检索与生成" in p, "verified claim not in web prompt"
assert "来源 A 与来源 B 对 RAG 定义有分歧" in p, "conflict not in web prompt"
assert "RAG 的具体性能基准数据" in p, "missing info not in web prompt"
assert "## 参考来源" in out["answer"], "safety net should add 参考来源"
print("[2] WEB evidence reaches generator prompt: OK")

# --- HYBRID: KB priority + sufficiency + evidence ---
llm2 = FakeLlm("## 定义\nRAG 是检索增强生成 [1]。")
g_hyb = AgenticRagGraph(store=FakeStore(), search_fn=lambda q, n: wsr, llm=llm2, settings=Settings())
hyb_state = {"question": "什么是rag", "retrieved_docs": [scored_doc("RAG 是检索增强生成。")], **ws_state}
out2 = g_hyb.generate_hybrid_answer(hyb_state)
p2 = llm2.prompts[-1]
assert "优先依据「知识库内容」" in p2, "KB priority note missing"
assert "不得因知识库内容较少而简化或缩短回答" in p2, "sufficiency note missing"
assert "知识库内容：" in p2, "KB context missing in hybrid"
assert "搜索结果：" in p2, "web refs missing in hybrid"
assert "RAG 结合检索与生成" in p2, "verified claim not in hybrid prompt"
assert "来源 A 与来源 B 对 RAG 定义有分歧" in p2, "conflict not in hybrid prompt"
print("[3] HYBRID priority note + evidence: OK")

# --- backward compat: plain-list search_fn ---
g3 = AgenticRagGraph(
    store=FakeStore(),
    search_fn=lambda q, n: [Reference(title="X", url="https://x", snippet="s")],
    llm=FakeLlm("ans"),
    settings=Settings(),
)
ws3 = g3.web_search({"question": "q"})
assert ws3["web_references"][0].title == "X"
assert ws3["web_verified_claims"] == []
print("[4] backward compat (plain list): OK")

# --- Cohere rerank node is wired + method exists + no-op without cohere ---
from search_orchestrator.graph import build_search_graph
from search_orchestrator.config import SearchOrchestratorConfig
from search_orchestrator.nodes import SearchNodes

cfg = SearchOrchestratorConfig.from_env()
compiled = build_search_graph(cfg, FakeLlm("{}"))  # would raise if nodes.rerank missing
nodes = SearchNodes(cfg, FakeLlm("{}"))
assert callable(nodes.rerank), "rerank method missing on SearchNodes"
st = {"filtered_results": [Reference(title="a", url="https://a", snippet="s")], "original_query": "q"}
out_r = nodes.rerank(st)
assert out_r["filtered_results"][0].title == "a", "rerank should be no-op without cohere"
print("[5] Cohere rerank node wired + no-op without key: OK")

print("\nALL CHECKS PASSED")
