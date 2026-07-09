from pathlib import Path
import os
import gc
import pickle
from typing import List, Any

from dotenv import load_dotenv

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough
from langchain_openai import OpenAIEmbeddings, ChatOpenAI


# =========================
# 0. 基础配置
# =========================

load_dotenv()

FILE_PATH = Path(r"E:\langchain\20250702\materials\程鹏第三版自动控制原理课本.pdf")

ARK_API_KEY = os.getenv("doubao_api_key")
DEEPSEEK_API_KEY = os.getenv("deepseek_api_key")

# 方舟 Coding Plan 专属 OpenAI 兼容接口地址（/api/coding/v3）
# 走该地址才能使用套餐内的 doubao-embedding-vision，无需单独开通模型；
# 若用 /api/v3 会报 ModelNotOpen（需单独开通）。
ARK_BASE_URL = "https://ark.cn-beijing.volces.com/api/coding/v3"

# 注意：这里必须填你火山方舟控制台实际开通的 embedding 模型名
# 方舟 Coding Plan 套餐内提供的 embedding 模型是 doubao-embedding-vision
# （对应 doubao-embedding-vision-251215；虽名为 vision，但可用于文本向量）
ARK_EMBEDDING_MODEL = "doubao-embedding-vision"

DEEPSEEK_BASE_URL = "https://api.deepseek.com"
DEEPSEEK_MODEL = "deepseek-chat"

OCR_CACHE_PATH = FILE_PATH.with_name(FILE_PATH.stem + "_ocr_cache.pkl")


def check_env() -> None:
    """检查必要配置是否存在。"""
    if not FILE_PATH.exists():
        raise FileNotFoundError(f"PDF 文件不存在：{FILE_PATH}")

    if not ARK_API_KEY:
        raise EnvironmentError(
            "未读取到 doubao_api_key，请先在 .env 里设置 doubao_api_key。"
        )

    if not DEEPSEEK_API_KEY:
        raise EnvironmentError(
            "未读取到 deepseek_api_key，请先在 .env 里设置 deepseek_api_key。"
        )


# =========================
# 1. OCR 工具函数
# =========================

def normalize_rapidocr_result(result: Any) -> str:
    """
    兼容不同 RapidOCR 版本的返回格式。
    常见旧格式：
        [
            [box, text, score],
            [box, text, score],
        ]
    某些新版本可能有 txts 属性。
    """
    if result is None:
        return ""

    # 新版本可能返回带 txts 属性的对象
    if hasattr(result, "txts"):
        txts = getattr(result, "txts", None)
        if txts:
            return "\n".join(str(t) for t in txts)

    lines = []

    try:
        for item in result:
            if isinstance(item, (list, tuple)) and len(item) >= 2:
                # item 通常是 [box, text, score]
                lines.append(str(item[1]))
            elif isinstance(item, dict):
                text = item.get("text") or item.get("rec_text")
                if text:
                    lines.append(str(text))
    except TypeError:
        return str(result)

    return "\n".join(lines)


def ocr_pil_image(ocr, pil_image) -> str:
    """
    对 PIL Image 做 OCR。
    RapidOCR 一般可以接收 numpy array。
    """
    import numpy as np

    image = pil_image.convert("RGB")
    image_np = np.array(image)

    result, _ = ocr(image_np)
    return normalize_rapidocr_result(result)


# 水印特征词：只出现在水印里、不会出现在自动控制原理正文里的字符串。
# 这份 PDF 每页都被叠加了「小悟空教育」考研营销水印（UTF-16 编码，pypdf 抽出来是乱码）。
WATERMARK_TOKENS = [
    "小悟空教育",
    "考研交流",
    "684415132",
    "购买辅导班",
    "淘宝搜索",
    "北航833",
    "26考研",
]


def is_garbage_text(text: str) -> bool:
    """
    判断 pypdf 抽出的文字是否为乱码字节串。
    PDF 字体编码损坏时，pypdf 会把 UTF-16 等字节当成单个字符返回，
    典型特征是含 `\x00` 等控制字符——正常文本里不会出现。
    """
    if not text:
        return True
    if "\x00" in text:
        return True
    bad = sum(1 for c in text if not (c.isprintable() or c in "\n\r\t "))
    return bad > len(text) * 0.3


def strip_watermark(text: str) -> str:
    """
    按行剔除水印行。
    OCR 也会读到页面上的可见水印，若不清理会污染每页检索。
    """
    if not text:
        return text
    kept = []
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        if any(tok in s for tok in WATERMARK_TOKENS):
            continue
        kept.append(line)
    return "\n".join(kept).strip()


def load_pdf_with_text_or_ocr(pdf_path: Path, min_text_chars: int = 30) -> List[Document]:
    """
    加载 PDF：
    1. 先用 pypdf 尝试抽取文字；
    2. 如果该页文字过少，则用 pypdfium2 渲染页面，再用 RapidOCR 识别。
    """
    from pypdf import PdfReader
    from rapidocr_onnxruntime import RapidOCR
    import pypdfium2 as pdfium

    reader = PdfReader(str(pdf_path))
    pdf = pdfium.PdfDocument(str(pdf_path))
    ocr = RapidOCR()

    docs: List[Document] = []
    total_pages = len(reader.pages)

    print(f"开始加载 PDF：{pdf_path}")
    print(f"总页数：{total_pages}")

    for i in range(total_pages):
        page_no = i + 1

        # 1. 优先尝试直接抽取文字
        try:
            raw = reader.pages[i].extract_text() or ""
        except Exception as e:
            print(f"第 {page_no} 页文本抽取失败，准备 OCR：{e}")
            raw = ""

        # 2. 判断 pypdf 抽出的文字是否可用：
        #    - 乱码（字体编码损坏，扫描件叠加水印时常发生）；
        #    - 或去掉水印后内容过少；
        #    满足任一条件都走 OCR，避免被数字水印骗过阈值而漏掉正文。
        text = strip_watermark(raw)
        if is_garbage_text(raw) or len(text.strip()) < min_text_chars:
            page = None
            try:
                page = pdf[i]

                # scale 越大越清晰，但越慢。2.0 通常够用。
                pil_image = page.render(scale=2.0).to_pil()
                text = strip_watermark(ocr_pil_image(ocr, pil_image))
                del pil_image
            except Exception as e:
                print(f"第 {page_no} 页 OCR 失败：{e}")
                text = ""
            finally:
                # pypdfium2 页面对象底层是 ctypes 句柄，不主动 close 会累积占用内存
                if page is not None:
                    page.close()

        text = text.strip()

        if text:
            docs.append(
                Document(
                    page_content=text,
                    metadata={
                        "page": page_no,
                        "source": str(pdf_path),
                    },
                )
            )

        if page_no % 10 == 0 or page_no == total_pages:
            print(f"已处理 {page_no}/{total_pages} 页，有效文档页数：{len(docs)}", flush=True)
            gc.collect()

    print(f"PDF 加载完成：共得到 {len(docs)} 页有效内容")
    return docs


def load_documents_with_cache(pdf_path: Path) -> List[Document]:
    """
    使用 pickle 缓存 OCR 结果，避免每次重复 OCR。
    """
    if OCR_CACHE_PATH.exists():
        print(f"发现 OCR 缓存，正在加载：{OCR_CACHE_PATH}")
        with open(OCR_CACHE_PATH, "rb") as f:
            documents = pickle.load(f)

        print(f"缓存加载完成，共 {len(documents)} 页")
        return documents

    documents = load_pdf_with_text_or_ocr(pdf_path)

    print(f"正在保存 OCR 缓存：{OCR_CACHE_PATH}")
    with open(OCR_CACHE_PATH, "wb") as f:
        pickle.dump(documents, f)

    return documents


# =========================
# 2. 文档切分
# =========================

def split_documents(documents: List[Document]) -> List[Document]:
    """
    中文教材类 PDF 的切分。
    chunk_size 可以根据问答效果调大或调小：
        - 太小：上下文不完整；
        - 太大：检索不精准，且 token 成本变高。
    """
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=1500,
        chunk_overlap=200,
        separators=[
            "\n\n",
            "\n",
            "。",
            "！",
            "？",
            "；",
            "，",
            " ",
            "",
        ],
    )

    print("正在切分文档...")
    splits = text_splitter.split_documents(documents)
    print(f"切分完成，共得到 {len(splits)} 个文本块")

    return splits


# =========================
# 3. 构建 Embedding 和向量库
# =========================

def build_embeddings() -> OpenAIEmbeddings:
    """
    使用火山方舟豆包 Embedding。
    注意：
        - model 必须是控制台实际开通的 embedding 模型名；
        - check_embedding_ctx_length=False 很关键，否则可能走 tiktoken，导致非 OpenAI 模型报错；
        - chunk_size=10 用于控制每批请求数量。
    """
    return OpenAIEmbeddings(
        model=ARK_EMBEDDING_MODEL,
        api_key=ARK_API_KEY,
        base_url=ARK_BASE_URL,
        check_embedding_ctx_length=False,
        chunk_size=10,
        max_retries=10,
    )


def build_vector_store(splits: List[Document]) -> InMemoryVectorStore:
    embeddings = build_embeddings()

    vector_store = InMemoryVectorStore(embedding=embeddings)

    print("正在向量化并写入内存向量库...")
    ids = vector_store.add_documents(documents=splits)

    print(f"向量库构建完成：已添加 {len(ids)}/{len(splits)} 个文本块")
    return vector_store


# =========================
# 4. 构建问答链
# =========================

def format_docs(docs: List[Document]) -> str:
    """
    把检索到的文档格式化进 prompt。
    加上页码，方便回答时追踪来源。
    """
    formatted = []

    for idx, doc in enumerate(docs, 1):
        page = doc.metadata.get("page", "未知页")
        source = doc.metadata.get("source", "")

        formatted.append(
            f"【片段 {idx}｜第 {page} 页｜来源：{source}】\n{doc.page_content}"
        )

    return "\n\n".join(formatted)


def build_qa_chain(retriever):
    model = ChatOpenAI(
        model=DEEPSEEK_MODEL,
        api_key=DEEPSEEK_API_KEY,
        base_url=DEEPSEEK_BASE_URL,
        temperature=0,
    )

    template = """
你是一个专业的文档问答助手。

请严格根据【文档内容】回答用户问题。

要求：
1. 如果文档中没有相关信息，请直接回答：“抱歉，文档中没有相关信息。”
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
            "context": retriever | format_docs,
            "question": RunnablePassthrough(),
        }
        | prompt
        | model
        | StrOutputParser()
    )

    return chain


# =========================
# 5. 主程序
# =========================

def main():
    check_env()

    documents = load_documents_with_cache(FILE_PATH)
    print(f"共加载 {len(documents)} 页文档")

    if not documents:
        raise RuntimeError("没有从 PDF 中提取到任何内容，请检查 PDF 是否可读或 OCR 是否正常。")

    splits = split_documents(documents)

    if not splits:
        raise RuntimeError("文档切分结果为空，请检查 OCR 结果。")

    vector_store = build_vector_store(splits)

    retriever = vector_store.as_retriever(
        search_type="similarity",
        search_kwargs={"k": 10},
    )

    chain = build_qa_chain(retriever)

    print("\n系统已准备完成。输入问题开始问答。输入 q / quit / exit 退出。")

    while True:
        question = input("\n请输入问题：").strip()

        if question.lower() in {"q", "quit", "exit"}:
            print("已退出。")
            break

        if not question:
            print("问题不能为空。")
            continue

        print("\n" + "=" * 80)
        print("检索到的文档片段：")

        retrieved_docs = retriever.invoke(question)

        for i, doc in enumerate(retrieved_docs, 1):
            page = doc.metadata.get("page", "未知页")
            preview = doc.page_content[:300].replace("\n", " ")

            print(f"\n--- 文档 {i}｜第 {page} 页 ---")
            print(preview)

        print("=" * 80 + "\n")

        try:
            result = chain.invoke(question)
            print("问答结果：")
            print(result)
        except Exception as e:
            print("问答链执行失败：")
            print(e)


if __name__ == "__main__":
    main()
