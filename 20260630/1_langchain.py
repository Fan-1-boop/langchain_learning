# 用于创建提示模板的类，可以动态插入变量
from langchain_core.prompts import PromptTemplate
# 与 OpenAI 兼容的接口类，DeepSeek 也可以用这个
from langchain_openai import ChatOpenAI
import os

# 创建 DeepSeek 聊天模型实例
llm = ChatOpenAI(
    model="deepseek-chat",
    api_key=os.getenv("deepseek_api_key"),
    base_url="https://api.deepseek.com"
)
# 创建一个提示模板
prompt = PromptTemplate.from_template("Summarize the following text:\n{text}")
# 将提示模板和模型连接起来
chain = prompt | llm

# 让用户输入文本
user_text = input("请输入要总结的文本：")

# 调用链并传入输入数据
result = chain.invoke({"text": user_text})
# 打印结果
print("\n总结结果：")
print(result)
