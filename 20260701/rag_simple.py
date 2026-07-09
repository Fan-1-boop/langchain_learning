import os
from langchain_community.document_loaders import TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnablePassthrough
from langchain_core.output_parsers import StrOutputParser

# ──────────────────────────────────────────────────────────────
# 简化版：先演示 RAG 流程，用简单的"检索"
# ──────────────────────────────────────────────────────────────

print("📄 1. 加载文档...")
loader = TextLoader("langchain_notes.md", encoding="utf-8")
documents = loader.load()
print(f"   加载了 {len(documents)} 个文档")

print("\n✂️  2. 切分文档...")
text_splitter = RecursiveCharacterTextSplitter(
    chunk_size=200,
    chunk_overlap=30,
    separators=["\n\n", "\n", "。", "！", "？", " ", ""]
)
splits = text_splitter.split_documents(documents)
print(f"   切成了 {len(splits)} 个块")

# 打印所有块
print("\n" + "="*60)
print("文档块预览：")
print("="*60)
for i, split in enumerate(splits):
    print(f"\n[块 {i+1}]")
    print(split.page_content)

# ──────────────────────────────────────────────────────────────
# 简化的"检索器"：用简单的关键词匹配
# ──────────────────────────────────────────────────────────────
def simple_retriever(query: str):
    """简单的关键词匹配检索"""
    results = []
    for split in splits:
        # 检查关键词是否在块中
        if any(keyword in split.page_content for keyword in query.split()):
            results.append(split)
    # 如果没找到，返回前2个
    if not results:
        results = splits[:2]
    return results

# ──────────────────────────────────────────────────────────────
# 构建 RAG 链
# ──────────────────────────────────────────────────────────────
print("\n🔗 3. 构建 RAG 链...")

template = """你是一个乐于助人的 AI 助手。请根据以下上下文信息回答问题。
如果上下文中没有相关信息，请诚实地说不知道，不要编造答案。

上下文：
{context}

问题：{question}

请用简洁清晰的语言回答：
"""

prompt = ChatPromptTemplate.from_template(template)

llm = ChatOpenAI(
    model="deepseek-chat",
    api_key=os.getenv("deepseek_api_key"),
    base_url="https://api.deepseek.com",
    temperature=0
)

def format_docs(docs):
    return "\n\n".join(doc.page_content for doc in docs)

# 用简单检索器
from langchain_core.runnables import RunnableLambda

rag_chain = (
    {
        "context": RunnableLambda(simple_retriever) | format_docs,
        "question": RunnablePassthrough()
    }
    | prompt
    | llm
    | StrOutputParser()
)

# ──────────────────────────────────────────────────────────────
# 测试
# ──────────────────────────────────────────────────────────────
print("\n🚀 4. 测试 RAG...")

questions = [
    "什么是 LCEL？",
    "LangGraph 是什么？",
    "LangChain 有哪些核心组件？",
]

for question in questions:
    print(f"\n\n{'='*60}")
    print(f"问题: {question}")
    print(f"{'='*60}")

    # 先看看检索到了什么
    docs = simple_retriever(question)
    print(f"\n[检索到的 {len(docs)} 个块]")
    for i, doc in enumerate(docs):
        print(f"\n{i+1}. {doc.page_content}")

    # RAG 回答
    print(f"\n[RAG 回答]")
    answer = rag_chain.invoke(question)
    print(answer)
