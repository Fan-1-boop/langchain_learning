"""Knowledge store abstraction over the current Chroma backend."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, List, Optional, Protocol

from langchain_core.documents import Document

from config import Settings
from kb.retriever import keyword_fallback
from kb.vectorstore import get_vectorstore
from qa.types import SaveCandidate


@dataclass
class ScoredDocument:
    """A retrieved document plus an optional normalized relevance score."""

    document: Document
    score: Optional[float] = None


class KnowledgeStore(Protocol):
    """Minimal interface kept stable for future vector store replacements."""

    def retrieve(self, query: str) -> List[ScoredDocument]:
        ...

    def source_exists(self, source: str) -> int:
        ...

    def add_documents(self, documents: Iterable[Document]) -> None:
        ...

    def add_save_candidate(self, candidate: SaveCandidate) -> str:
        ...

    def delete_source(self, source: str) -> None:
        ...


class ChromaKnowledgeStore:
    """Chroma-backed implementation used by the current project."""

    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or Settings()

    def retrieve(self, query: str) -> List[ScoredDocument]:
        vs = get_vectorstore()
        docs: List[ScoredDocument] = []

        try:
            # 先使用 similarity_search 避免负分数警告
            raw_hits = vs.similarity_search(query, k=self.settings.retrieval_k)
            docs = [ScoredDocument(document=doc, score=None) for doc in raw_hits]
        except Exception:
            docs = []

        if len(docs) < self.settings.retrieval_k:
            docs = self._append_keyword_fallback(query, docs)

        return docs[: self.settings.retrieval_k]

    def source_exists(self, source: str) -> int:
        vs = get_vectorstore()
        ids = set()
        for key in ("source", "source_id"):
            try:
                existing = vs._collection.get(where={key: source})
                ids.update(existing.get("ids", []))
            except Exception:
                continue
        return len(ids)

    def add_documents(self, documents: Iterable[Document]) -> None:
        docs = list(documents)
        if docs:
            get_vectorstore().add_documents(docs)

    def add_save_candidate(self, candidate: SaveCandidate) -> str:
        existing_count = self.source_exists(candidate.source_id)
        if existing_count:
            return f"⚠️ 该联网整理结果已在知识库中：{candidate.source_id}\n（已有 {existing_count} 个文本块）"

        metadata = dict(candidate.metadata)
        metadata.setdefault("source", candidate.source_id)
        metadata.setdefault("source_id", candidate.source_id)
        metadata.setdefault("modality", "text")
        doc = Document(page_content=candidate.content, metadata=metadata)
        self.add_documents([doc])
        return f"✅ 已保存本次联网整理结果到知识库：{candidate.source_id}"

    def delete_source(self, source: str) -> None:
        vs = get_vectorstore()
        try:
            vs.delete(where={"source": source})
        except Exception:
            vs.delete(where={"source_id": source})

    def _append_keyword_fallback(
        self,
        query: str,
        scored_docs: List[ScoredDocument],
    ) -> List[ScoredDocument]:
        seen = {
            self._doc_key(item.document)
            for item in scored_docs
        }
        fallback_docs = keyword_fallback(query, self._load_all_documents(), k=self.settings.retrieval_k)
        for doc in fallback_docs:
            key = self._doc_key(doc)
            if key not in seen:
                scored_docs.append(ScoredDocument(document=doc, score=None))
                seen.add(key)
        return scored_docs

    def _load_all_documents(self) -> List[Document]:
        try:
            raw = get_vectorstore()._collection.get(include=["documents", "metadatas"])
        except Exception:
            return []

        documents = raw.get("documents") or []
        metadatas = raw.get("metadatas") or []
        return [
            Document(page_content=text or "", metadata=meta or {})
            for text, meta in zip(documents, metadatas)
        ]

    @staticmethod
    def _doc_key(doc: Document) -> str:
        metadata = doc.metadata or {}
        source = metadata.get("source", "")
        page = metadata.get("page", "")
        return f"{source}|{page}|{doc.page_content[:80]}"
