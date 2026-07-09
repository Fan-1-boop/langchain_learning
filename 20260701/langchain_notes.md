# LangChain 学习笔记

## 什么是 LangChain？
LangChain 是一个用于开发由语言模型驱动的应用程序的框架。它提供了一套工具、组件和接口，简化了构建 LLM 应用的过程。

## LCEL (LangChain Expression Language)
LCEL 是 LangChain 的管道语法，使用 | 符号来连接不同的组件，例如：prompt | llm | parser。

## LangChain 核心组件
1. Models (模型)：ChatOpenAI, Anthropic 等
2. Prompts (提示词)：PromptTemplate, ChatPromptTemplate
3. Chains (链)：将多个组件连接起来
4. Agents (代理)：能自主决策和使用工具
5. Memory (记忆)：保存对话历史
6. Retrievers (检索器)：从知识库检索相关信息

## LangGraph
LangGraph 是 LangChain 的一个扩展，用于构建有状态的、多角色的代理应用。它支持节点、边、条件分支，比普通的链更灵活。

## 常用工具
- DuckDuckGo 搜索
- Python REPL
- 计算器
- 数据库查询
