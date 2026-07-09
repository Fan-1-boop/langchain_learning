import os
from openai import OpenAI

# 直接用 OpenAI SDK
client = OpenAI(
    # 系统环境变量设置api_key
    api_key=os.getenv("deepseek_api_key"),
    base_url="https://api.deepseek.com",
)
completion=client.chat.completions.create(
    model="deepseek-chat",
    messages=[
        {"role": "user", "content": "What is the capital of France?"}
    ]
)
print(completion.choices[0].message.content)