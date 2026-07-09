import os
# 基础文本加载器
from langchain_community.document_loaders import TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_openai import ChatOpenAI
from langchain_community.vectorstores import Chroma
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnablePassthrough
from langchain_core.output_parsers import StrOutputParser

# ──────────────────────────────────────────────────────────────
# 第 1 步：加载文档
# ──────────────────────────────────────────────────────────────
print("📄 1. 加载文档...")
loader = TextLoader("langchain_notes.md", encoding="utf-8")
documents = loader.load()
# for document in loader.lazy_load():
#     print(document)
print(f"   加载了 {len(documents)} 个文档")

# ──────────────────────────────────────────────────────────────
# 第 2 步：切分文档
# ──────────────────────────────────────────────────────────────
print("\n✂️  2. 切分文档...")
text_splitter = RecursiveCharacterTextSplitter(
    chunk_size=200,      # 每块约 200 字符
    chunk_overlap=30,    # 重叠 30 字符
    separators=["\n\n", "\n", "。", "！", "？", " ", ""]
)
splits = text_splitter.split_documents(documents)
print(f"   切成了 {len(splits)} 个块")

# 打印前 2 个块看看
for i, split in enumerate(splits[:2]):
    print(f"\n   块 {i+1}:")
    print(f"   {split.page_content[:80]}...")

# ──────────────────────────────────────────────────────────────
# 第 3 步：向量化 + 存入向量数据库
# ──────────────────────────────────────────────────────────────
print("\n🔢 3. 向量化 + 存入向量数据库...")
# 使用本地 Embedding 模型（不需要 API Key）
embeddings = HuggingFaceEmbeddings(
    model_name="shibing624/text2vec-base-chinese",  # 中文友好的模型
    model_kwargs={'device': 'cpu'},
    encode_kwargs={'normalize_embeddings': True}
)

# 创建 Chroma 向量库
vectorstore = Chroma.from_documents(
    documents=splits,
    embedding=embeddings,
    persist_directory="./chroma_db"  # 保存到磁盘
)
print("   向量数据库已创建")

# ──────────────────────────────────────────────────────────────
# 第 4 步：创建检索器
# ──────────────────────────────────────────────────────────────
print("\n🔍 4. 创建检索器...")
retriever = vectorstore.as_retriever(
    search_kwargs={"k": 2}  # 每次检索最相关的 2 个块
)

# 测试一下检索
query = "什么是 LCEL？"
print(f"\n   测试检索: '{query}'")
docs = retriever.invoke(query)
for i, doc in enumerate(docs):
    print(f"\n   检索结果 {i+1}:")
    print(f"   {doc.page_content}")

# ──────────────────────────────────────────────────────────────
# 第 5 步：构建 RAG 链
# ──────────────────────────────────────────────────────────────
print("\n🔗 5. 构建 RAG 链...")

# 提示词模板
template = """你是一个乐于助人的 AI 助手。请根据以下上下文信息回答问题。
如果上下文中没有相关信息，请诚实地说不知道，不要编造答案。

上下文：
{context}

问题：{question}

请用简洁清晰的语言回答：
"""

prompt = ChatPromptTemplate.from_template(template)

# 创建 LLM
llm = ChatOpenAI(
    model="deepseek-chat",
    api_key=os.getenv("deepseek_api_key"),
    base_url="https://api.deepseek.com",
    temperature=0
)

# 🔑 RAG 链：检索 → 格式化上下文 → 提示词 → LLM → 输出解析
def format_docs(docs):
    return "\n\n".join(doc.page_content for doc in docs)

rag_chain = (
    {"context": retriever | format_docs, "question": RunnablePassthrough()}
    | prompt
    | llm
    | StrOutputParser()
)

# ──────────────────────────────────────────────────────────────
# 第 6 步：测试 RAG
# ──────────────────────────────────────────────────────────────
print("\n🚀 6. 测试 RAG...")

questions = [
    "什么是 LCEL？",
    "LangGraph 是什么？",
    "LangChain 有哪些核心组件？",
    "LangChain 能用来做什么？"
]

for question in questions:
    print(f"\n\n{'='*60}")
    print(f"问题: {question}")
    print(f"{'='*60}")

    # 先看看检索到了什么
    docs = retriever.invoke(question)
    print(f"\n[检索到的内容]")
    for i, doc in enumerate(docs):
        print(f"\n{i+1}. {doc.page_content}")

    # RAG 回答
    print(f"\n[RAG 回答]")
    answer = rag_chain.invoke(question)
    print(answer)
