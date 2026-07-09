import json
import unittest
from types import SimpleNamespace

from config import Settings
from qa.pipeline import AnswerOrchestrator
from qa.types import Reference


class FakeStore:
    def __init__(self, hits=None):
        self.hits = hits or []
        self.saved = []

    def retrieve(self, query):
        return self.hits

    def add_save_candidate(self, candidate):
        self.saved.append(candidate)
        return f"saved:{candidate.source_id}"


class FakeLlm:
    def __init__(self, responses):
        self.responses = list(responses)
        self.prompts = []

    def invoke(self, prompt):
        self.prompts.append(prompt)
        if not self.responses:
            raise AssertionError("No fake LLM response left")
        return SimpleNamespace(content=self.responses.pop(0))


def scored_doc(text, source="doc.md", page=1, score=0.9):
    doc = SimpleNamespace(
        page_content=text,
        metadata={"source": source, "page": page},
    )
    return SimpleNamespace(document=doc, score=score)


class QaPipelineTests(unittest.TestCase):
    def test_kb_hit_answers_without_web_or_save_candidate(self):
        store = FakeStore(hits=[scored_doc("RAG 是检索增强生成。")])
        llm = FakeLlm([
            json.dumps({"has_answer": True, "reason": "命中定义"}),
            "RAG 是检索增强生成，依据 doc.md 第 1 页。",
        ])

        result = AnswerOrchestrator(
            store=store,
            search_fn=lambda query, max_results: self.fail("web search should not run"),
            llm=llm,
            settings=Settings(),
        ).answer("什么是 RAG？")

        self.assertEqual(result.answer_source, "knowledge_base")
        self.assertIn("检索增强生成", result.answer)
        self.assertIsNone(result.save_candidate)
        self.assertEqual(result.references[0].source, "doc.md")

    def test_kb_miss_uses_web_and_builds_save_candidate(self):
        refs = [
            Reference(title="Result A", url="https://a.example", snippet="A summary"),
            Reference(title="Result B", url="https://b.example", snippet="B summary"),
        ]
        store = FakeStore()
        llm = FakeLlm(["联网整理答案正文。"])

        result = AnswerOrchestrator(
            store=store,
            search_fn=lambda query, max_results: refs,
            llm=llm,
            settings=Settings(search_max_results=2),
        ).answer("今天有什么新消息？")

        self.assertEqual(result.answer_source, "web_search")
        self.assertIn("参考链接", result.answer)
        self.assertIn("https://a.example", result.answer)
        self.assertIsNotNone(result.save_candidate)
        self.assertEqual(result.save_candidate.metadata["origin"], "web_search")
        self.assertIn("references_json", result.save_candidate.metadata)

    def test_no_kb_and_no_web_results_returns_none(self):
        result = AnswerOrchestrator(
            store=FakeStore(),
            search_fn=lambda query, max_results: [],
            llm=FakeLlm([]),
            settings=Settings(),
        ).answer("完全搜不到的问题")

        self.assertEqual(result.answer_source, "none")
        self.assertIsNone(result.save_candidate)
        self.assertIn("未找到", result.answer)

    def test_save_candidate_delegates_to_store_once(self):
        store = FakeStore()
        refs = [Reference(title="Result", url="https://example.com", snippet="summary")]
        orchestrator = AnswerOrchestrator(
            store=store,
            search_fn=lambda query, max_results: refs,
            llm=FakeLlm(["联网答案。"]),
            settings=Settings(),
        )

        result = orchestrator.answer("测试问题")
        message = orchestrator.save_candidate(result.save_candidate)

        self.assertTrue(message.startswith("saved:web_search:"))
        self.assertEqual(len(store.saved), 1)


if __name__ == "__main__":
    unittest.main()

