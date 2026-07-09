"""Deterministic KB-first, web-fallback question answering flow."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Callable, List, Optional, Protocol

from config import (
    DEEPSEEK_API_KEY,
    DEEPSEEK_BASE_URL,
    DEEPSEEK_MODEL,
    Settings,
)
from qa.types import AnswerResult, Reference, SaveCandidate


class DocumentLike(Protocol):
    page_content: str
    metadata: dict


class ScoredDocumentLike(Protocol):
    document: DocumentLike
    score: Optional[float]


class StoreLike(Protocol):
    def retrieve(self, query: str) -> List[ScoredDocumentLike]:
        ...

    def add_save_candidate(self, candidate: SaveCandidate) -> str:
        ...


class LlmLike(Protocol):
    def invoke(self, prompt: str):
        ...


JUDGE_PROMPT = """你是知识库问答的证据审查员。请判断【知识库片段】是否值得用来回答【用户问题】。

注意：宁可误判相关，也不漏判！只要片段和问题有一丝关联，就返回 true。

只输出 JSON，不要输出额外文本：
{{"has_answer": true 或 false, "reason": "一句话说明"}}

判断标准：
1. 片段出现了问题中的任何关键词 → true
2. 片段讨论的主题和问题相关 → true
3. 片段来自同一个领域/课程 → true
4. 只有完全无关时才返回 false

【知识库片段】
{context}

【用户问题】
{question}
""".strip()


KB_ANSWER_PROMPT = """你是「知源」的知识库问答模块。请根据【知识库片段】回答【用户问题】。

要求：
1. 不要编造片段中没有的信息，但可以基于片段进行合理的解释和整理。
2. 如果片段内容不完整，先说明"根据知识库中的相关内容："，然后给出能提供的信息。
3. 回答清晰、分点。
4. 能标注页码或来源时标注。

【知识库片段】
{context}

【用户问题】
{question}

请给出回答：
""".strip()


WEB_ANSWER_PROMPT = """你是「知源」的联网搜索整理模块。请根据【搜索结果】回答【用户问题】。

要求：
1. 综合多个结果，避免只复述单条摘要。
2. 结论后给出“参考链接”，用 [1]、[2] 这样的编号对应搜索结果。
3. 如果搜索结果不足以回答，请明确说明不确定。

【搜索结果】
{context}

【用户问题】
{question}

请给出中文答案：
""".strip()


class AnswerOrchestrator:
    """Runs the KB-first flow and creates save candidates for web answers."""

    def __init__(
        self,
        store: Optional[StoreLike] = None,
        search_fn: Optional[Callable[[str, int], List[Reference]]] = None,
        llm: Optional[LlmLike] = None,
        settings: Optional[Settings] = None,
    ):
        self.settings = settings or Settings()
        self.store = store or self._default_store()
        self.search_fn = search_fn or self._default_search
        self.llm = llm or self._default_llm()

    def answer(self, question: str) -> AnswerResult:
        # 先判断是不是闲聊/问候
        if self._is_chitchat(question):
            return AnswerResult(
                answer=self._generate_chitchat_reply(question),
                answer_source="direct",
                references=[],
                save_candidate=None,
            )

        hits = self.store.retrieve(question)

        # 如果有检索结果，先判断是否真的相关
        if hits and self._has_relevant_kb_content(question, hits):
            try:
                answer = self._generate_kb_answer(question, hits)
                refs = self._references_from_docs(hits)
                return AnswerResult(
                    answer=answer,
                    answer_source="knowledge_base",
                    references=refs,
                    save_candidate=None,
                )
            except Exception:
                pass

        # 知识库不行再联网搜索
        refs = self.search_fn(question, self.settings.search_max_results)
        if not refs:
            return AnswerResult(
                answer="抱歉，知识库中没有相关信息，联网搜索也未找到可用结果。",
                answer_source="none",
                references=[],
                save_candidate=None,
            )

        answer = self._generate_web_answer(question, refs)
        candidate = self._build_save_candidate(question, answer, refs)
        return AnswerResult(
            answer=answer,
            answer_source="web_search",
            references=refs,
            save_candidate=candidate,
        )

    def _is_chitchat(self, question: str) -> bool:
        """简单判断是否是闲聊/问候语。"""
        q = question.strip().lower()
        chitchats = {
            "你好", "您好", "hi", "hello", "hey",
            "早上好", "下午好", "晚上好",
            "在吗", "在么", "有人吗",
            "谢谢", "感谢", "多谢",
            "再见", "拜拜", "bye",
        }
        # 精确匹配或包含匹配
        return q in chitchats or any(c in q for c in chitchats)

    def _generate_chitchat_reply(self, question: str) -> str:
        """生成简单的闲聊回复。"""
        q = question.strip().lower()
        if any(w in q for w in ("谢谢", "感谢", "多谢")):
            return "不客气！有其他问题随时问我。"
        if any(w in q for w in ("再见", "拜拜", "bye")):
            return "再见！有问题随时回来。"
        return "你好！我是知源，你的知识库问答助手。有什么问题想问我吗？"

    def _has_relevant_kb_content(self, question: str, hits: List[ScoredDocumentLike]) -> bool:
        """判断知识库内容是否真的与问题相关。

        通用方案：既然向量检索已经召回了这些文档，说明 embedding 认为相关，
        我们直接让 LLM 来判断，不做硬编码的关键词过滤。
        """
        if not hits:
            return False

        # 策略：只要有检索结果，就用 LLM 判断
        # 因为向量检索已经做了初步筛选
        return self._has_kb_answer(question, hits)

    def save_candidate(self, candidate: SaveCandidate) -> str:
        return self.store.add_save_candidate(candidate)

    def _has_kb_answer(self, question: str, hits: List[ScoredDocumentLike]) -> bool:
        if not hits:
            return False

        context = self._format_docs(hits)
        prompt = JUDGE_PROMPT.format(context=context, question=question)
        try:
            raw = self._invoke_llm(prompt)
            parsed = self._extract_json(raw)
            return bool(parsed.get("has_answer"))
        except Exception:
            return False

    def _generate_kb_answer(self, question: str, hits: List[ScoredDocumentLike]) -> str:
        prompt = KB_ANSWER_PROMPT.format(context=self._format_docs(hits), question=question)
        try:
            return self._invoke_llm(prompt).strip()
        except Exception:
            return "抱歉，知识库中找到了相关片段，但生成回答时失败。"

    def _generate_web_answer(self, question: str, refs: List[Reference]) -> str:
        prompt = WEB_ANSWER_PROMPT.format(
            context=self._format_web_refs(refs),
            question=question,
        )
        try:
            answer = self._invoke_llm(prompt).strip()
        except Exception:
            answer = self._fallback_web_answer(question, refs)
        return self._ensure_reference_links(answer, refs)

    def _build_save_candidate(
        self,
        question: str,
        answer: str,
        refs: List[Reference],
    ) -> SaveCandidate:
        source_id = self._web_source_id(question, refs)
        references_json = json.dumps([ref.to_dict() for ref in refs], ensure_ascii=False)
        content = (
            f"问题：{question}\n\n"
            f"联网整理答案：\n{answer}\n\n"
            f"参考链接：\n{self._reference_lines(refs)}"
        )
        metadata = {
            "source": source_id,
            "source_id": source_id,
            "origin": "web_search",
            "query": question,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "references_json": references_json,
            "modality": "text",
        }
        return SaveCandidate(content=content, metadata=metadata, source_id=source_id)

    def _format_docs(self, hits: List[ScoredDocumentLike]) -> str:
        parts = []
        for index, hit in enumerate(hits, 1):
            doc = hit.document
            metadata = doc.metadata or {}
            source = metadata.get("source", "")
            page = metadata.get("page", "未知页")
            score = "" if hit.score is None else f"｜相关度：{hit.score:.3f}"
            parts.append(
                f"【片段 {index}｜来源：{source}｜页码：{page}{score}】\n"
                f"{doc.page_content}"
            )
        return "\n\n".join(parts)

    def _references_from_docs(self, hits: List[ScoredDocumentLike]) -> List[Reference]:
        refs: List[Reference] = []
        seen = set()
        for hit in hits:
            doc = hit.document
            metadata = doc.metadata or {}
            source = str(metadata.get("source", ""))
            page = metadata.get("page")
            key = (source, str(page))
            if key in seen:
                continue
            seen.add(key)
            title = source or "知识库片段"
            snippet = (doc.page_content or "")[:200]
            refs.append(
                Reference(
                    title=title,
                    url=source,
                    snippet=snippet,
                    source=source,
                    page=None if page is None else str(page),
                )
            )
        return refs

    def _format_web_refs(self, refs: List[Reference]) -> str:
        lines = []
        for index, ref in enumerate(refs, 1):
            lines.append(f"[{index}] {ref.title}\nURL: {ref.url}\n摘要: {ref.snippet}")
        return "\n\n".join(lines)

    def _reference_lines(self, refs: List[Reference]) -> str:
        return "\n".join(
            f"[{index}] {ref.title} - {ref.url}"
            for index, ref in enumerate(refs, 1)
        )

    def _ensure_reference_links(self, answer: str, refs: List[Reference]) -> str:
        if not refs:
            return answer
        if any(ref.url and ref.url in answer for ref in refs):
            return answer
        return f"{answer}\n\n参考链接：\n{self._reference_lines(refs)}"

    def _fallback_web_answer(self, question: str, refs: List[Reference]) -> str:
        snippets = "\n".join(
            f"- {ref.title}: {ref.snippet}"
            for ref in refs[:3]
        )
        return f"知识库中没有相关信息。根据联网搜索，关于「{question}」可参考：\n{snippets}"

    def _invoke_llm(self, prompt: str) -> str:
        response = self.llm.invoke(prompt)
        return str(getattr(response, "content", response))

    def _extract_json(self, text: str) -> dict:
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end == -1 or end < start:
            raise ValueError(f"LLM did not return JSON: {text}")
        return json.loads(text[start : end + 1])

    def _web_source_id(self, question: str, refs: List[Reference]) -> str:
        payload = question + "\n" + "\n".join(ref.url for ref in refs)
        digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]
        return f"web_search:{digest}"

    def _default_store(self) -> StoreLike:
        from kb.store import ChromaKnowledgeStore

        return ChromaKnowledgeStore(settings=self.settings)

    def _default_search(self, query: str, max_results: int) -> List[Reference]:
        from mcp_tools.search_core import search_web

        return search_web(query, max_results=max_results)

    def _default_llm(self) -> LlmLike:
        from langchain.chat_models import init_chat_model

        return init_chat_model(
            model=DEEPSEEK_MODEL,
            api_key=DEEPSEEK_API_KEY,
            base_url=DEEPSEEK_BASE_URL,
            model_provider="openai",
            temperature=0,
        )

