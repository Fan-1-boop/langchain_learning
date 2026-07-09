# 快速入门指南

## 5分钟快速体验

### 1. 环境准备

```bash
# 克隆项目
cd resume_project

# 安装依赖
pip install -r requirements.txt

# 设置 API Key
export deepseek_api_key="your_api_key"
```

---

### 2. 运行第一个 RAG 示例

```bash
cd 02_rag_systems
python 01_simple_rag.py
```

这将：
- 创建一个示例文档
- 加载并切分
- 使用关键词检索
- 回答问题

---

### 3. 尝试向量检索 RAG

```bash
python 02_vector_rag.py
```

注意：首次运行会下载 HuggingFace 模型，需要一些时间。

---

### 4. 体验带记忆的聊天

```bash
cd ../03_langgraph_agents
python 01_simple_memory.py
```

---

## 项目快速导航

### 我想学习...

| 目标 | 推荐文件 |
|------|----------|
| LangChain 基础链 | `01_langchain_basics/01_simple_chain.py` |
| RAG 基本概念 | `02_rag_systems/01_simple_rag.py` |
| 向量检索 | `02_rag_systems/02_vector_rag.py` |
| PDF OCR 问答 | `02_rag_systems/03_pdf_ocr_rag.py` |
| 对话记忆 | `03_langgraph_agents/01_simple_memory.py` |
| Checkpointer | `03_langgraph_agents/02_checkpointer_memory.py` |
| 人机交互 | `03_langgraph_agents/03_human_in_the_loop.py` |
| MCP 服务器 | `04_mcp_servers/01_math_server.py` |
| MCP 客户端 | `04_mcp_servers/03_mcp_client.py` |

---

## 使用 PDF OCR RAG

### 准备工作

1. 准备一个 PDF 文件（可以是扫描版）
2. 确保安装了 OCR 相关依赖：
```bash
pip install pypdf pypdfium2 rapidocr-onnxruntime
```

### 代码示例

```python
from 03_pdf_ocr_rag import PDFOCRRAG

# 创建 RAG 系统
rag = PDFOCRRAG(
    pdf_path="your_document.pdf",
    doubao_api_key="your_key",
    deepseek_api_key="your_key"
)

# 构建（会进行 OCR，首次较慢）
rag.build()

# 交互式问答
rag.chat()

# 或者单次提问
answer = rag.ask("什么是自动控制原理？")
print(answer)
```

### 注意事项

- 首次运行会进行 OCR，结果会缓存
- 扫描版 PDF OCR 时间较长，请耐心等待
- 确保 PDF 清晰，OCR 效果更好

---

## 使用 MCP 服务器

### 启动数学服务器

```bash
cd 04_mcp_servers
python 01_math_server.py
```

### 启动天气服务器

```bash
python 02_weather_server.py
```

### 在另一个终端使用客户端

```bash
python 03_mcp_client.py
```

---

## 常见问题

### Q: 依赖安装失败？

A: 尝试分步安装，或者使用国内镜像：
```bash
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

### Q: HuggingFace 模型下载慢？

A: 设置镜像：
```bash
export HF_ENDPOINT=https://hf-mirror.com
```

### Q: OCR 效果不好？

A: 尝试：
1. 提高 PDF 清晰度
2. 调整 `scale` 参数（默认为 2.0）
3. 检查是否有水印干扰

### Q: 如何切换到其他 LLM？

A: 修改模型初始化代码：
```python
# DeepSeek
ChatOpenAI(
    model="deepseek-chat",
    api_key=os.getenv("deepseek_api_key"),
    base_url="https://api.deepseek.com"
)

# OpenAI
ChatOpenAI(model="gpt-4")

# 其他兼容 OpenAI 格式的模型...
```

---

## 下一步

- 查看完整的 [README.md](../README.md)
- 阅读 [learning_notes.md](learning_notes.md) 学习详细知识点
- 尝试修改示例代码，加入自己的想法
- 构建自己的 AI 应用！

---

## 获取帮助

- 阅读代码注释
- 查看官方文档
- 搜索相关问题
- 提出 Issue

---

祝你学习愉快！🎉
