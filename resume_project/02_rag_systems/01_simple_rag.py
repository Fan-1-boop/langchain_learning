"""
RAG（检索增强生成）基础示例 - 关键词检索版本
演示 RAG 的核心概念：文档加载 → 切分 → 检索 → 生成回答
"""

from langchain_community.document_loaders import TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnablePassthrough, RunnableLambda
from langchain_core.output_parsers import StrOutputParser
import os


class SimpleKeywordRAG:
    """简单的关键词匹配 RAG 系统"""

    def __init__(self, document_path: str):
        self.document_path = document_path
        self.documents = None
        self.splits = None
        self.chain = None

    def load_documents(self):
        """加载文档"""
        print(f"📄 正在加载文档：{self.document_path}")
        loader = TextLoader(self.document_path, encoding="utf-8")
        self.documents = loader.load()
        print(f"   加载了 {len(self.documents)} 个文档")

    def split_documents(
        self,
        chunk_size: int = 200,
        chunk_overlap: int = 30,
        language: str = "chinese"
    ):
        """切分文档为较小的块"""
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

    def keyword_retriever(self, query: str):
        """简单的关键词匹配检索"""
        results = []
        keywords = query.split()

        for split in self.splits:
            # 检查关键词是否在块中
            if any(keyword in split.page_content for keyword in keywords):
                results.append(split)

        # 如果没找到，返回前3个
        if not results:
            results = self.splits[:3]

        return results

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
            {
                "context": RunnableLambda(self.keyword_retriever) | format_docs,
                "question": RunnablePassthrough()
            }
            | prompt
            | llm
            | StrOutputParser()
        )

    def ask(self, question: str, show_retrieval: bool = True):
        """提问并获取回答"""
        if show_retrieval:
            docs = self.keyword_retriever(question)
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

## LangGraph
LangGraph 构建在 LangChain 之上，用于构建更复杂的代理。
支持状态管理、条件分支、循环等功能。
特别适合构建多步推理的 AI 代理。

## RAG (Retrieval-Augmented Generation)
RAG 通过检索相关文档来增强生成能力。
流程通常是：加载文档 → 切分 → 向量化 → 检索 → 生成。
可以显著减少幻觉问题。
    """.strip()

    with open("sample_notes.md", "w", encoding="utf-8") as f:
        f.write(sample_content)

    # 使用示例
    rag = SimpleKeywordRAG("sample_notes.md")
    rag.load_documents()
    rag.split_documents(chunk_size=100, chunk_overlap=20)
    rag.build_chain()

    # 测试问题
    questions = [
        "什么是 LCEL？",
        "LangGraph 有什么特点？",
        "RAG 的流程是什么？"
    ]

    for question in questions:
        print(f"\n\n{'='*60}")
        print(f"问题: {question}")
        print(f"{'='*60}")
        answer = rag.ask(question)
        print(answer)


if __name__ == "__main__":
    main()
