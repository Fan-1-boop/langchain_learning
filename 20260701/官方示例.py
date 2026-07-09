# 高级文档加载器
from langchain_docling.loader import DoclingLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_core.retrievers import BaseRetriever
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough
from langchain.chat_models import init_chat_model
import os
from langchain_openai import OpenAIEmbeddings


FILE_PATH = "https://arxiv.org/pdf/2408.09869"

loader = DoclingLoader(file_path=FILE_PATH)

# # Load all documents
# documents = loader.load()

# 切分器
text_splitter = RecursiveCharacterTextSplitter(chunk_size=200, chunk_overlap=20)

# 收集所有切分后的块
all_splits = []

# For large datasets, lazily load documents
for document in loader.lazy_load():
    print(f"处理文档: {document.metadata.get('source', 'unknown')}")

    # 切分文档
    splits=text_splitter.split_documents([document])

    # 将切分后的块添加到列表中
    all_splits.extend(splits)

    print(f"   切成了 {len(splits)} 个块")
print(f"\n总共得到 {len(all_splits)} 个块")


# 向量化 使用本地 Embedding 模型
embeddings = HuggingFaceEmbeddings(
    model_name="sentence-transformers/all-mpnet-base-v2",
    model_kwargs={'device': 'cpu'},
    encode_kwargs={'normalize_embeddings': True}
)


# embeddings = OpenAIEmbeddings(
#     model="doubao-embedding-vision",  # 文本 embedding 模型
#     api_key="ark-ff2574f7-212f-4b07-9563-e1dc0cf208da-7f4e2",
#     base_url="https://ark.cn-beijing.volces.com/api/coding/v3"
# )


# 创建向量存储
vector_store = InMemoryVectorStore(embedding=embeddings)

# 原来的一次性添加（会报错） 用豆包嵌入模型的时候，261块超出豆包模型最大限制
documents_ids = vector_store.add_documents(documents=all_splits)

# # 改成分批添加（每批 200 个）
# batch_size = 200
# all_ids = []
# for i in range(0, len(all_splits), batch_size):
#     batch = all_splits[i:i+batch_size]
#     ids = vector_store.add_documents(documents=batch)
#     all_ids.extend(ids)
#     print(f"已添加 {len(all_ids)}/{len(all_splits)} 个文档")

# print(f"向量存储中总共有 {len(documents_ids)} 个文档")
# similar_docs = vector_store.similarity_search("什么是OCR？", k=3)
# print(similar_docs)

retriever = vector_store.as_retriever(
    search_type="similarity",  
    search_kwargs={"k": 10}
)

model=init_chat_model(
    model="deepseek-chat",
    api_key=os.getenv("deepseek_api_key"),
    base_url="https://api.deepseek.com",
    model_provider="openai",
)

template = """你是一个专业的文档问答助手。请根据以下文档内容回答用户的问题。如果文档中没有相关信息，请直接回答“抱歉，文档中没有相关信息。”。
文档内容: {context}
问题: {question}
"""

prompt = ChatPromptTemplate.from_template(template)


def format_docs(docs):
    return "\n\n".join(doc.page_content for doc in docs)

chain = (
    {"context": retriever | format_docs, "question": RunnablePassthrough()}
    | prompt
    | model
    | StrOutputParser()
)

result = chain.invoke("What is OCR？")

print("\n问答结果：")
print(result)




