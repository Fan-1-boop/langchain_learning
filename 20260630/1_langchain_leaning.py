from langchain_core.prompts import PromptTemplate
from langchain_openai import ChatOpenAI
import os
from langchain.chat_models import init_chat_model

# 用 LangChain 的 ChatOpenAI，封装openai SDK
# 只对应openai的模型，无法切换模型提供商
# llm=ChatOpenAI(
#     model="deepseek-chat",
#     api_key=os.getenv("deepseek_api_key"),
#     base_url="https://api.deepseek.com"
# )

# 推荐方式 只需改model_provider即可切换模型提供商
llm=init_chat_model(
    model="deepseek-chat",
    api_key=os.getenv("deepseek_api_key"),
    base_url="https://api.deepseek.com",
    model_provider="openai"
)


prompt=PromptTemplate.from_template("将下面这段文字进行润色:\n{text}")

chain=prompt|llm


result=chain.invoke({"text":"LangChain 专注于构建称为链的步骤序列，而 LangGraph 更进一步，通过添加内存、分支和反馈回路，使您的 AI 更加智能和灵活。"})

print("\n润色结果：")
print(result.content)