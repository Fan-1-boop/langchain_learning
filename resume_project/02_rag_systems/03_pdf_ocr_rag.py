"""
PDF OCR RAG 系统
完整的文档问答系统，支持扫描版 PDF，包含 OCR、水印过滤、缓存等功能
"""

from pathlib import Path
import os
import gc
import pickle
from typing import List, Any

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough
from langchain_openai import OpenAIEmbeddings, ChatOpenAI


class PDFOCRRAG:
    """支持 OCR 的 PDF 文档问答系统"""

    def __init__(
        self,
        pdf_path: str,
        doubao_api_key: str = None,
        deepseek_api_key: str = None
    ):
        self.pdf_path = Path(pdf_path)
        self.doubao_api_key = doubao_api_key or os.getenv("doubao_api_key")
        self.deepseek_api_key = deepseek_api_key or os.getenv("deepseek_api_key")

        self.ark_base_url = "https://ark.cn-beijing.volces.com/api/coding/v3"
        self.ark_embedding_model = "doubao-embedding-vision"
        self.deepseek_base_url = "https://api.deepseek.com"
        self.deepseek_model = "deepseek-chat"

        self.ocr_cache_path = self.pdf_path.with_name(
            self.pdf_path.stem + "_ocr_cache.pkl"
        )

        self.documents = None
        self.splits = None
        self.vector_store = None
        self.retriever = None
        self.chain = None

        # 水印特征词
        self.watermark_tokens = [
            "小悟空教育", "考研交流", "684415132",
            "购买辅导班", "淘宝搜索", "北航833", "26考研"
        ]

    def is_garbage_text(self, text: str) -> bool:
        """判断是否为乱码字节串"""
        if not text:
            return True
        if "\x00" in text:
            return True
        bad = sum(1 for c in text if not (c.isprintable() or c in "\n\r\t "))
        return bad > len(text) * 0.3

    def strip_watermark(self, text: str) -> str:
        """剔除水印行"""
        if not text:
            return text
        kept = []
        for line in text.splitlines():
            s = line.strip()
            if not s:
                continue
            if any(tok in s for tok in self.watermark_tokens):
                continue
            kept.append(line)
        return "\n".join(kept).strip()

    def normalize_rapidocr_result(self, result: Any) -> str:
        """兼容不同 RapidOCR 版本的返回格式"""
        if result is None:
            return ""

        if hasattr(result, "txts"):
            txts = getattr(result, "txts", None)
            if txts:
                return "\n".join(str(t) for t in txts)

        lines = []
        try:
            for item in result:
                if isinstance(item, (list, tuple)) and len(item) >= 2:
                    lines.append(str(item[1]))
                elif isinstance(item, dict):
                    text = item.get("text") or item.get("rec_text")
                    if text:
                        lines.append(str(text))
        except TypeError:
            return str(result)

        return "\n".join(lines)

    def ocr_pil_image(self, ocr, pil_image) -> str:
        """对 PIL 图像进行 OCR"""
        import numpy as np
        image = pil_image.convert("RGB")
        image_np = np.array(image)
        result, _ = ocr(image_np)
        return self.normalize_rapidocr_result(result)

    def load_pdf_with_text_or_ocr(
        self,
        min_text_chars: int = 30,
        scale: float = 2.0
    ) -> List[Document]:
        """
        加载 PDF：
        1. 先用 pypdf 尝试抽取文字
        2. 如果文字过少或乱码，用 OCR 识别
        """
        from pypdf import PdfReader
        from rapidocr_onnxruntime import RapidOCR
        import pypdfium2 as pdfium

        reader = PdfReader(str(self.pdf_path))
        pdf = pdfium.PdfDocument(str(self.pdf_path))
        ocr = RapidOCR()

        docs = []
        total_pages = len(reader.pages)

        print(f"开始加载 PDF：{self.pdf_path}")
        print(f"总页数：{total_pages}")

        for i in range(total_pages):
            page_no = i + 1

            try:
                raw = reader.pages[i].extract_text() or ""
            except Exception as e:
                print(f"第 {page_no} 页文本抽取失败，准备 OCR：{e}")
                raw = ""

            text = self.strip_watermark(raw)
            if self.is_garbage_text(raw) or len(text.strip()) < min_text_chars:
                page = None
                try:
                    page = pdf[i]
                    pil_image = page.render(scale=scale).to_pil()
                    text = self.strip_watermark(self.ocr_pil_image(ocr, pil_image))
                    del pil_image
                except Exception as e:
                    print(f"第 {page_no} 页 OCR 失败：{e}")
                    text = ""
                finally:
                    if page is not None:
                        page.close()

            text = text.strip()

            if text:
                docs.append(
                    Document(
                        page_content=text,
                        metadata={
                            "page": page_no,
                            "source": str(self.pdf_path),
                        },
                    )
                )

            if page_no % 10 == 0 or page_no == total_pages:
                print(f"已处理 {page_no}/{total_pages} 页，有效文档：{len(docs)}", flush=True)
                gc.collect()

        print(f"PDF 加载完成：共得到 {len(docs)} 页有效内容")
        return docs

    def load_documents_with_cache(self, force_reload: bool = False) -> List[Document]:
        """使用缓存加载 OCR 结果"""
        if not force_reload and self.ocr_cache_path.exists():
            print(f"发现 OCR 缓存，正在加载：{self.ocr_cache_path}")
            with open(self.ocr_cache_path, "rb") as f:
                documents = pickle.load(f)
            print(f"缓存加载完成，共 {len(documents)} 页")
            return documents

        documents = self.load_pdf_with_text_or_ocr()

        print(f"正在保存 OCR 缓存：{self.ocr_cache_path}")
        with open(self.ocr_cache_path, "wb") as f:
            pickle.dump(documents, f)

        return documents

    def split_documents(
        self,
        chunk_size: int = 1500,
        chunk_overlap: int = 200,
        language: str = "chinese"
    ) -> List[Document]:
        """切分文档"""
        print("正在切分文档...")

        if language == "chinese":
            separators = ["\n\n", "\n", "。", "！", "？", "；", "，", " ", ""]
        else:
            separators = ["\n\n", "\n", " ", ""]

        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=separators,
        )

        splits = text_splitter.split_documents(self.documents)
        print(f"切分完成，共得到 {len(splits)} 个文本块")
        return splits

    def build_embeddings(self) -> OpenAIEmbeddings:
        """构建 Embedding 模型"""
        return OpenAIEmbeddings(
            model=self.ark_embedding_model,
            api_key=self.doubao_api_key,
            base_url=self.ark_base_url,
            check_embedding_ctx_length=False,
            chunk_size=10,
            max_retries=10,
        )

    def build_vector_store(self, splits: List[Document]):
        """构建向量存储"""
        embeddings = self.build_embeddings()
        vector_store = InMemoryVectorStore(embedding=embeddings)

        print("正在向量化并写入内存向量库...")
        ids = vector_store.add_documents(documents=splits)
        print(f"向量库构建完成：已添加 {len(ids)}/{len(splits)} 个文本块")

        return vector_store

    def format_docs(self, docs: List[Document]) -> str:
        """格式化检索到的文档，包含页码信息"""
        formatted = []
        for idx, doc in enumerate(docs, 1):
            page = doc.metadata.get("page", "未知页")
            source = doc.metadata.get("source", "")
            formatted.append(
                f"【片段 {idx}｜第 {page} 页｜来源：{source}】\n{doc.page_content}"
            )
        return "\n\n".join(formatted)

    def build_qa_chain(self, retriever):
        """构建问答链"""
        model = ChatOpenAI(
            model=self.deepseek_model,
            api_key=self.deepseek_api_key,
            base_url=self.deepseek_base_url,
            temperature=0,
        )

        template = """
你是一个专业的文档问答助手。

请严格根据【文档内容】回答用户问题。

要求：
1. 如果文档中没有相关信息，请直接回答："抱歉，文档中没有相关信息。"
2. 不要编造文档中没有的内容。
3. 如果能回答，请尽量给出清晰、分点、可理解的解释。
4. 回答中可以标明依据来自第几页。
5. 如果 OCR 文本明显有错别字，请在不改变原意的前提下合理修正。

【文档内容】
{context}

【用户问题】
{question}

请给出回答：
        """.strip()

        prompt = ChatPromptTemplate.from_template(template)

        chain = (
            {
                "context": retriever | self.format_docs,
                "question": RunnablePassthrough(),
            }
            | prompt
            | model
            | StrOutputParser()
        )

        return chain

    def build(self, force_reload: bool = False):
        """构建完整的 RAG 系统"""
        self.documents = self.load_documents_with_cache(force_reload=force_reload)

        if not self.documents:
            raise RuntimeError("没有从 PDF 中提取到任何内容")

        self.splits = self.split_documents()

        if not self.splits:
            raise RuntimeError("文档切分结果为空")

        self.vector_store = self.build_vector_store(self.splits)

        self.retriever = self.vector_store.as_retriever(
            search_type="similarity",
            search_kwargs={"k": 10},
        )

        self.chain = self.build_qa_chain(self.retriever)

    def ask(self, question: str, show_retrieval: bool = True):
        """提问并获取回答"""
        if show_retrieval:
            retrieved_docs = self.retriever.invoke(question)
            print("\n" + "=" * 80)
            print("检索到的文档片段：")

            for i, doc in enumerate(retrieved_docs, 1):
                page = doc.metadata.get("page", "未知页")
                preview = doc.page_content[:300].replace("\n", " ")
                print(f"\n--- 文档 {i}｜第 {page} 页 ---")
                print(preview)

            print("=" * 80 + "\n")

        result = self.chain.invoke(question)
        return result

    def chat(self):
        """交互式聊天"""
        print("\n系统已准备完成。输入问题开始问答。输入 q / quit / exit 退出。")

        while True:
            question = input("\n请输入问题：").strip()

            if question.lower() in {"q", "quit", "exit"}:
                print("已退出。")
                break

            if not question:
                print("问题不能为空。")
                continue

            try:
                result = self.ask(question)
                print("\n问答结果：")
                print(result)
            except Exception as e:
                print("问答链执行失败：")
                print(e)


def main():
    # 示例使用（需要实际 PDF 文件）
    print("PDF OCR RAG 系统")
    print("=" * 60)
    print("\n这个系统支持：")
    print("1. 扫描版 PDF 的 OCR 识别")
    print("2. 水印过滤和乱码检测")
    print("3. OCR 结果缓存（避免重复处理）")
    print("4. 来源页码标注")
    print("\n请将 PDF 文件路径填入代码中使用。")


if __name__ == "__main__":
    main()
