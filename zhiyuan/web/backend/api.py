"""API routes for ZhiYuan web backend."""
import sys
from pathlib import Path
from typing import List, Optional

# Add parent directory to path to import zhiyuan modules
web_backend_dir = Path(__file__).parent
zhiyuan_root = web_backend_dir.parent.parent
sys.path.insert(0, str(zhiyuan_root))

from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse

from config import ensure_dirs, Settings
from qa.pipeline import AnswerOrchestrator
from qa.types import AnswerResult as PipelineAnswerResult, Reference as PipelineReference, SaveCandidate as PipelineSaveCandidate
from kb.store import ChromaKnowledgeStore
from check_kb import check_kb_contents
from mcp_tools.search_core import search_web

from .schemas import (
    ChatRequest,
    AnswerResult,
    Reference,
    SaveCandidate,
    KBStatus,
    AddSourceRequest,
    SaveCandidateRequest,
    WebSearchRequest,
    MessageResponse,
    ErrorResponse,
)

router = APIRouter(prefix="/api", tags=["api"])

# Global orchestrator instance
_orchestrator: Optional[AnswerOrchestrator] = None
_kb_store: Optional[ChromaKnowledgeStore] = None


def get_orchestrator() -> AnswerOrchestrator:
    """Get or create the AnswerOrchestrator singleton."""
    global _orchestrator
    if _orchestrator is None:
        ensure_dirs()
        _orchestrator = AnswerOrchestrator()
    return _orchestrator


def get_kb_store() -> ChromaKnowledgeStore:
    """Get or create the ChromaKnowledgeStore singleton."""
    global _kb_store
    if _kb_store is None:
        ensure_dirs()
        _kb_store = ChromaKnowledgeStore()
    return _kb_store


def convert_reference(ref: PipelineReference) -> Reference:
    """Convert pipeline Reference to schema Reference."""
    return Reference(
        title=ref.title,
        url=ref.url,
        snippet=ref.snippet,
        source=ref.source,
        page=ref.page,
    )


def convert_save_candidate(candidate: Optional[PipelineSaveCandidate]) -> Optional[SaveCandidate]:
    """Convert pipeline SaveCandidate to schema SaveCandidate."""
    if candidate is None:
        return None
    return SaveCandidate(
        content=candidate.content,
        metadata=candidate.metadata,
        source_id=candidate.source_id,
    )


def convert_answer_result(result: PipelineAnswerResult) -> AnswerResult:
    """Convert pipeline AnswerResult to schema AnswerResult."""
    return AnswerResult(
        answer=result.answer,
        answer_source=result.answer_source,
        references=[convert_reference(r) for r in result.references],
        save_candidate=convert_save_candidate(result.save_candidate),
    )


@router.post("/chat", response_model=AnswerResult, responses={500: {"model": ErrorResponse}})
async def chat(request: ChatRequest):
    """Ask a question and get an answer."""
    try:
        orchestrator = get_orchestrator()
        result = orchestrator.answer(
            request.question,
            enable_web_search=request.enable_web_search,
            search_mode=request.search_mode
        )
        return convert_answer_result(result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/kb/status", response_model=KBStatus)
async def get_kb_status():
    """Get knowledge base status."""
    try:
        contents = check_kb_contents()
        return KBStatus(
            collection_name=contents["collection_name"],
            doc_count=contents["doc_count"],
            sources=contents["sources"],
            source_pages=contents["source_pages"],
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/kb/sources", response_model=List[str])
async def list_sources():
    """List all sources in the knowledge base."""
    try:
        contents = check_kb_contents()
        return contents["sources"]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/kb/add", response_model=MessageResponse)
async def add_source(request: AddSourceRequest):
    """Add a source to the knowledge base."""
    try:
        from pathlib import Path
        from typing import List, Optional
        from langchain_core.documents import Document
        from kb.smart_splitter import make_smart_splitter, SplitterMode

        def _load_and_split_source(path: str, mode: Optional[SplitterMode] = None) -> List[Document]:
            """根据来源类型加载并切分文档。"""
            path_lower = path.lower()

            # 1. 在线 URL
            if path_lower.startswith("http://") or path_lower.startswith("https://"):
                from ingest.docling_loader import load_online_doc
                # URL 无法判断大小，默认用 balanced 或用户指定的 mode
                use_fast_loader = (mode == SplitterMode.FAST)
                if mode == SplitterMode.FAST:
                    return load_online_doc(path, chunk_size=3000, chunk_overlap=200, use_fast_loader=True)
                elif mode == SplitterMode.FINE:
                    return load_online_doc(path, chunk_size=800, chunk_overlap=150, use_fast_loader=False)
                else:
                    return load_online_doc(path, chunk_size=1500, chunk_overlap=200, use_fast_loader=True)

            p = Path(path)
            if not p.exists():
                raise FileNotFoundError(f"文件不存在：{path}")

            # 2. PDF 文件
            if path_lower.endswith(".pdf"):
                from ingest.ocr_pipeline import load_documents_with_cache
                docs = load_documents_with_cache(p)
                # 获取 PDF 页数
                try:
                    from pypdf import PdfReader
                    reader = PdfReader(str(p))
                    page_count = len(reader.pages)
                except:
                    page_count = None
                # 使用智能分块
                splitter, desc = make_smart_splitter(mode=mode, file_path=p, page_count=page_count)
                print(f"  切分策略：{desc}")
                return splitter.split_documents(docs)

            # 3. PPTX 文件
            if path_lower.endswith(".pptx"):
                from ingest.pptx_loader import load_pptx
                docs = load_pptx(path)
                splitter, desc = make_smart_splitter(mode=mode, file_path=p)
                print(f"  切分策略：{desc}")
                splits = splitter.split_documents(docs)
                # 确保 source metadata 正确设置
                for split in splits:
                    split.metadata.setdefault("source", path)
                    split.metadata.setdefault("modality", "text")
                return splits

            # 4. 文本文件（md/txt）
            if path_lower.endswith(".md") or path_lower.endswith(".txt"):
                from ingest.text_loader import load_text
                docs = load_text(path)
                splitter, desc = make_smart_splitter(mode=mode, file_path=p)
                print(f"  切分策略：{desc}")
                splits = splitter.split_documents(docs)
                # 确保 source metadata 正确设置
                for split in splits:
                    split.metadata.setdefault("source", path)
                    split.metadata.setdefault("modality", "text")
                return splits

            raise ValueError(f"不支持的文件类型：{path}（支持 .pdf/.pptx/.md/.txt/URL）")

        # 先检查是否已存在
        store = get_kb_store()
        existing_count = store.source_exists(request.path)
        if existing_count > 0:
            return MessageResponse(
                message=f"⚠️ 该来源已在知识库中：{request.path}\n（已有 {existing_count} 个文本块）",
                status="ok"
            )

        # 解析模式
        splitter_mode = None
        if request.mode:
            mode_lower = request.mode.lower()
            if mode_lower == "fast":
                splitter_mode = SplitterMode.FAST
            elif mode_lower == "fine":
                splitter_mode = SplitterMode.FINE
            elif mode_lower == "balanced":
                splitter_mode = SplitterMode.BALANCED

        # 加载并切分文档
        splits = _load_and_split_source(request.path, mode=splitter_mode)
        if not splits:
            return MessageResponse(
                message=f"没有可入库的内容：{request.path}",
                status="ok"
            )

        # 写入知识库
        store.add_documents(splits)

        return MessageResponse(
            message=f"✅ 成功入库：{request.path}\n共 {len(splits)} 个文本块已加入知识库。",
            status="ok"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/kb/source/{source:path}", response_model=MessageResponse)
async def delete_source(source: str):
    """Delete a source from the knowledge base."""
    try:
        store = get_kb_store()
        store.delete_source(source)
        return MessageResponse(
            message=f"✅ 已从知识库删除来源：{source}",
            status="ok"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/kb/save-candidate", response_model=MessageResponse)
async def save_candidate(request: SaveCandidateRequest):
    """Save a candidate to the knowledge base."""
    try:
        store = get_kb_store()
        pipeline_candidate = PipelineSaveCandidate(
            content=request.content,
            metadata=request.metadata,
            source_id=request.source_id,
        )
        message = store.add_save_candidate(pipeline_candidate)
        return MessageResponse(message=message, status="ok")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/web/search", response_model=List[Reference])
async def web_search(request: WebSearchRequest):
    """Search the web directly."""
    try:
        results = search_web(request.query, max_results=request.max_results)
        return [convert_reference(r) for r in results]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "ok", "service": "zhiyuan-web-backend"}
