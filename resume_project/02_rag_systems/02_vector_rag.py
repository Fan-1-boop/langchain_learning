"""
RAG（检索增强生成）进阶示例 - 向量检索版本
使用向量数据库和 Embedding 进行语义相似度检索
"""

from langchain_community.document_loaders import TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import Chroma
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnablePassthrough
from langchain_core.output_parsers import StrOutputParser
import os


class VectorRAG:
    """基于向量检索的 RAG 系统"""

    def __init__(
        self,
        document_path: str,
        persist_dir: str = "./chroma_db",
        embedding_type: str = "local"  # "local" 或 "openai"
    ):
        self.document_path = document_path
        self.persist_dir = persist_dir
        self.embedding_type = embedding_type
        self.documents = None
        self.splits = None
        self.vectorstore = None
        self.retriever = None
        self.chain = None

    def load_documents(self):
        """加载文档"""
        print(f"📄 正在加载文档：{self.document_path}")
        loader = TextLoader(self.document_path, encoding="utf-8")
        self.documents = loader.load()
        print(f"   加载了 {len(self.documents)} 个文档")

    def split_documents(
        self,
        chunk_size: int = 500,
        chunk_overlap: int = 50,
        language: str = "chinese"
    ):
        """切分文档"""
        print("✂️  正在切分文档...")

        if language == "chinese":
            separators = ["\n\n", "\n", "。", "！", "？", "；", " ", ""]
        else:
            separators = ["\n\n", "\n", " ", ""]

        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=separators
        )

        self.splits = text_splitter.split_documents(self.documents)
        print(f"   切成了 {len(self.splits)} 个块")

    def create_embeddings(self):
        """创建 Embedding 模型"""
        print("🔢 正在创建 Embedding 模型...")

        if self.embedding_type == "local":
            embeddings = HuggingFaceEmbeddings(
                model_name="shibing624/text2vec-base-chinese",
                model_kwargs={'device': 'cpu'},
                encode_kwargs={'normalize_embeddings': True}
            )
        else:
            embeddings = OpenAIEmbeddings(
                model="text-embedding-3-small",
                api_key=os.getenv("openai_api_key"),
            )

        return embeddings

    def build_vectorstore(self):
        """构建向量数据库"""
        print("💾 正在构建向量数据库...")

        embeddings = self.create_embeddings()

        self.vectorstore = Chroma.from_documents(
            documents=self.splits,
            embedding=embeddings,
            persist_directory=self.persist_dir
        )

        print("   向量数据库已创建")

    def build_retriever(self, k: int = 3):
        """构建检索器"""
        print("🔍 正在创建检索器...")
        self.retriever = self.vectorstore.as_retriever(
            search_kwargs={"k": k}
        )

    def build_chain(self):
        """构建 RAG 链"""
        print("🔗 正在构建 RAG 链...")

        template = """你是一个乐于助人的 AI 助手。请根据以下上下文信息回答问题。
如果上下文中没有相关信息，请诚实地说不知道，不要编造答案。

上下文：
{context}

问题：{question}

请用简洁清晰的语言回答："""

        prompt = ChatPromptTemplate.from_template(template)

        llm = ChatOpenAI(
            model="deepseek-chat",
            api_key=os.getenv("deepseek_api_key"),
            base_url="https://api.deepseek.com",
            temperature=0
        )

        def format_docs(docs):
            return "\n\n".join(doc.page_content for doc in docs)

        self.chain = (
            {"context": self.retriever | format_docs, "question": RunnablePassthrough()}
            | prompt
            | llm
            | StrOutputParser()
        )

    def ask(self, question: str, show_retrieval: bool = True):
        """提问并获取回答"""
        if show_retrieval:
            docs = self.retriever.invoke(question)
            print(f"\n[检索到的 {len(docs)} 个相关片段]")
            for i, doc in enumerate(docs):
                preview = doc.page_content[:100].replace("\n", " ")
                print(f"\n{i+1}. {preview}...")

        print(f"\n[RAG 回答]")
        answer = self.chain.invoke(question)
        return answer


def main():
    # 创建一个示例文档
    sample_content = """
# LangChain 学习笔记

## LCEL (LangChain Expression Language)
LCEL 是 LangChain 用于构建链的声明式方法。
可以使用 | 运算符将各个组件连接起来。
比如：prompt | model | output_parser

LCEL 支持流式输出、异步调用、批处理等高级功能。
是 LangChain 中构建应用的核心方式。

## LangGraph
LangGraph 构建在 LangChain 之上，用于构建更复杂的代理。
支持状态管理、条件边、循环等功能。
特别适合构建多步推理的 AI 代理。

LangGraph 的核心概念包括：State（状态）、Nodes（节点）、Edges（边）。
Checkpointer 用于保存和恢复对话状态。

## RAG (Retrieval-Augmented Generation)
RAG 通过检索相关文档来增强生成能力。
流程通常是：加载文档 → 切分 → 向量化 → 检索 → 生成。
可以显著减少幻觉问题，提高回答的准确性。

向量检索的关键是语义相似度，而非简单的关键词匹配。
常用的向量数据库有 Chroma、FAISS、Pinecone 等。
    """.strip()

    with open("sample_notes_v2.md", "w", encoding="utf-8") as f:
        f.write(sample_content)

    # 使用示例
    rag = VectorRAG(
        "sample_notes_v2.md",
        persist_dir="./chroma_db_demo",
        embedding_type="local"
    )
    rag.load_documents()
    rag.split_documents(chunk_size=200, chunk_overlap=30)
    rag.build_vectorstore()
    rag.build_retriever(k=2)
    rag.build_chain()

    # 测试问题
    questions = [
        "什么是 LCEL？它有什么特点？",
        "LangGraph 的核心概念是什么？",
        "RAG 相比纯生成有什么优势？"
    ]

    for question in questions:
        print(f"\n\n{'='*60}")
        print(f"问题: {question}")
        print(f"{'='*60}")
        answer = rag.ask(question)
        print(answer)


if __name__ == "__main__":
    main()
