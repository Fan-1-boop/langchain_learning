# DataPilot：从 0 构建数据分析 AI Agent 项目学习规划


## 1. 项目一句话定位

DataPilot 是一个面向表格数据的 AI Agent 工作流平台。

用户上传 CSV 或 Excel 文件，并用自然语言提出分析目标，例如：

> 帮我分析这份销售数据，找出异常月份，画出趋势图，并生成一份报告。

系统自动完成：

1. 理解用户需求
2. 规划分析步骤
3. 调用数据读取、清洗、统计、画图、报告生成等工具
4. 记录每一步执行过程
5. 输出可下载的分析报告

## 2. 为什么选择这个方向

这个方向很适合作为 AI Agent 入门到进阶项目，因为它不是简单聊天机器人，而是一个“会做事”的系统。

它能展示 AI Agent 行业看重的能力：

- 任务理解：AI 能不能看懂用户想做什么
- 工具调用：AI 能不能选择正确的数据工具
- 工作流规划：AI 能不能把任务拆成多个步骤
- 多 Agent 协作：不同角色的 Agent 能不能分工合作
- 可观测性：系统能不能展示每一步做了什么
- 可靠性：失败了能不能报错、重试、让用户确认
- 产品化：能不能做成一个真实可用的应用

## 3. 最终项目形态

最终你要做的不是一个“问答机器人”，而是一个完整的小型 Agent 产品。

用户看到的是一个网页：

- 左侧：上传数据文件
- 中间：显示 AI 生成的分析流程
- 右侧：显示执行日志、图表、报告
- 下方：AI 对话框，可以继续追问或修改分析目标

系统背后运行的是：

```text
用户问题
  ↓
Planner Agent 规划步骤
  ↓
Data Agent 读取并识别数据
  ↓
Cleaning Agent 清洗数据
  ↓
Analysis Agent 做统计分析
  ↓
Chart Agent 生成图表
  ↓
Report Agent 写报告
  ↓
Reviewer Agent 检查结果
```

## 4. 和当前卫星项目的关系

当前项目可以作为参考，但不要直接照搬。

你可以学习它的思想：

- 节点：每个算法都是一个独立模块
- 工作流：节点之间可以连接
- 执行器：按照连接顺序执行节点
- 报告生成：最后输出 Word 或网页报告
- AI 助手：根据用户需求生成工作流

但新项目应该更简洁：

- 不从卫星领域开始，而是做通用数据分析
- 不一开始接 MongoDB，可以先用本地文件和 SQLite
- 不一开始做复杂画布，可以先用“步骤列表”
- 不一开始做很多算法，先做 4 到 6 个核心工具
- 不一开始做多 Agent 并发，先做顺序执行

## 5. 推荐技术栈

### 后端

推荐：

- Python
- FastAPI
- pandas
- matplotlib 或 plotly
- openpyxl
- python-docx
- SQLite

原因：

- Python 最适合数据分析和 AI Agent
- FastAPI 比 Flask 更适合做现代 API 项目
- pandas 是数据处理核心
- SQLite 足够支撑学习和作品集 MVP

### 前端

推荐两种路线：

第一阶段可以用简单方案：

- HTML
- CSS
- JavaScript
- fetch API

第二阶段再升级：

- React 或 Vue
- Tailwind CSS
- ECharts 或 Plotly

如果你现在前端基础一般，建议先不要陷进复杂前端框架。Agent 能力比页面炫酷更重要。

### AI 模型

可选：

- OpenAI API
- 通义千问 / DashScope
- DeepSeek API
- 本地 Ollama

建议先用云端 API，等项目跑通后再兼容 Ollama。

## 6. 核心概念学习顺序

### 第 1 阶段：普通数据分析程序

先不要碰 Agent，先学会普通程序怎么分析数据。

你要掌握：

- 读取 CSV / Excel
- 查看列名、行数、缺失值
- 计算均值、最大值、最小值、标准差
- 发现异常值
- 画折线图、柱状图、散点图
- 生成简单文本总结

阶段成果：

```text
上传一个 CSV
系统返回数据概览、统计结果和一张图
```

### 第 2 阶段：工具化

把每个能力拆成工具。

例如：

- `read_file_tool`
- `profile_data_tool`
- `clean_data_tool`
- `analyze_data_tool`
- `chart_tool`
- `report_tool`

每个工具只做一件事。

工具统一输入输出：

```text
输入：一个字典，包含文件路径、参数、上一步结果
输出：一个字典，包含状态、数据、消息、元信息
```

阶段成果：

```text
你可以手动按顺序调用多个工具，完成一次完整分析。
```

### 第 3 阶段：工作流执行器

做一个简单执行器。

它负责：

- 接收步骤列表
- 按顺序执行每个工具
- 把前一步输出传给下一步
- 保存每一步日志
- 出错时停止或跳过

示例流程：

```text
[
  "读取文件",
  "生成数据概览",
  "清洗缺失值",
  "统计分析",
  "生成图表",
  "生成报告"
]
```

阶段成果：

```text
系统能自动执行一个固定工作流。
```

### 第 4 阶段：Planner Agent

加入第一个真正的 AI Agent：Planner Agent。

它负责根据用户需求生成分析步骤。

例如用户说：

> 分析销售额趋势，找出异常月份，并生成报告。

Planner Agent 输出：

```text
1. 读取数据
2. 识别时间列和销售额列
3. 计算月度趋势
4. 检测异常月份
5. 生成趋势图
6. 生成报告
```

阶段成果：

```text
用户用自然语言提出需求，系统自动生成工作流。
```

### 第 5 阶段：多 Agent 协作

把系统拆成多个角色。

推荐角色：

| Agent | 职责 |
|---|---|
| Planner Agent | 理解需求，规划步骤 |
| Data Agent | 读取文件，识别字段 |
| Cleaning Agent | 处理缺失值、异常值、格式问题 |
| Analysis Agent | 做统计、趋势、异常分析 |
| Chart Agent | 选择图表并生成图片 |
| Report Agent | 写分析报告 |
| Reviewer Agent | 检查结果是否完整、是否有明显错误 |

注意：一开始不需要真的让它们并发运行。先让它们顺序协作。

阶段成果：

```text
系统从“工具流水线”升级为“多角色 Agent 系统”。
```

### 第 6 阶段：产品化

最后再补产品能力。

包括：

- 任务历史
- 执行日志
- 报告下载
- 失败重试
- 用户确认关键步骤
- 保存常用工作流模板
- 结果评分
- Demo 页面

阶段成果：

```text
项目可以作为作品集展示。
```

## 7. MVP 最小可行版本

不要一开始做太大。

第一个版本只做这些：

### 必须有

- 上传 CSV 文件
- 用户输入分析目标
- AI 生成一个步骤列表
- 系统执行：
  - 读取文件
  - 数据概览
  - 基础统计
  - 生成一张图
  - 生成 Markdown 报告
- 页面展示执行日志和最终报告

### 暂时不要做

- 登录注册
- 权限系统
- 多用户
- 复杂画布拖拽
- 多数据库支持
- 实时协作
- 超复杂报表
- 太多 Agent

MVP 的重点不是功能多，而是链路完整：

```text
自然语言任务 → Agent 规划 → 工具执行 → 可解释结果
```

## 8. 推荐项目目录结构

```text
datapilot/
  app/
    main.py
    api/
      files.py
      workflows.py
      agents.py
    agents/
      planner_agent.py
      data_agent.py
      analysis_agent.py
      report_agent.py
      reviewer_agent.py
    tools/
      read_file.py
      profile_data.py
      clean_data.py
      analyze_data.py
      create_chart.py
      generate_report.py
    workflow/
      executor.py
      models.py
    storage/
      database.py
      file_store.py
  frontend/
    index.html
    app.js
    style.css
  data/
    uploads/
    outputs/
  docs/
    project-plan.md
    learning-notes.md
  tests/
```

## 9. 数据流设计

一次完整任务的数据流：

```text
用户上传文件
  ↓
后端保存文件
  ↓
用户输入分析目标
  ↓
Planner Agent 生成工作流
  ↓
Workflow Executor 执行每一步
  ↓
每个 Tool / Agent 返回结构化结果
  ↓
系统保存日志、图表、报告
  ↓
前端展示结果
```

每一步都要有日志，例如：

```text
Step 1: 读取文件成功，共 1200 行，12 列
Step 2: 检测到 3 个缺失值
Step 3: 生成销售趋势图
Step 4: 报告生成完成
```

## 10. Agent 输出格式建议

每个 Agent 都返回统一格式：

```text
status: success / error
message: 给人看的说明
data: 机器可继续处理的数据
artifacts: 生成的文件，例如图表、报告
metadata: 执行时间、使用工具、参数等
```

这样做的好处：

- 执行器更容易调度
- 前端更容易展示
- 出错更容易定位
- 后续更容易加评估系统

## 11. 项目阶段里程碑

### Milestone 1：本地脚本版

目标：不用网页，只用命令行跑通。

能力：

- 读取 CSV
- 输出数据概览
- 生成一张图
- 生成 Markdown 报告

完成标志：

```text
运行一个 Python 脚本，就能从 CSV 生成报告。
```

### Milestone 2：后端 API 版

目标：用 FastAPI 提供接口。

能力：

- 上传文件 API
- 创建分析任务 API
- 获取任务结果 API

完成标志：

```text
用浏览器或 Postman 调接口，可以完成一次分析。
```

### Milestone 3：单 Agent 规划版

目标：加入 Planner Agent。

能力：

- 用户输入自然语言
- AI 输出步骤列表
- 系统执行步骤

完成标志：

```text
不同用户需求会生成不同分析流程。
```

### Milestone 4：多 Agent 版

目标：拆成多个 Agent 角色。

能力：

- Planner 负责规划
- Analysis 负责分析
- Chart 负责画图
- Report 负责写报告
- Reviewer 负责检查

完成标志：

```text
执行日志里能清楚看到不同 Agent 的分工。
```

### Milestone 5：网页作品集版

目标：做成可展示项目。

能力：

- 文件上传页面
- 任务输入框
- 工作流步骤展示
- 执行日志展示
- 图表展示
- 报告下载

完成标志：

```text
别人打开你的项目，就能理解并体验它。
```

## 12. 每个阶段需要学习什么

### Python 基础

- 函数
- 类
- 字典和列表
- 文件读写
- 异常处理
- 模块拆分

### 数据分析

- pandas 读取 CSV / Excel
- DataFrame 基础操作
- 缺失值处理
- 分组统计
- 时间序列基础
- matplotlib / plotly 画图

### 后端开发

- HTTP 请求
- REST API
- FastAPI
- 文件上传
- JSON 输入输出
- 后端项目结构

### AI Agent

- Prompt 设计
- 工具调用
- 规划与执行
- 结构化输出
- 多 Agent 分工
- Agent 记忆与任务历史
- Agent 评估

### 工程能力

- Git
- 虚拟环境
- requirements.txt
- 日志系统
- 单元测试
- README
- 项目演示视频

## 13. 作品集展示重点

做完后，你的 README 应该突出这些点：

### 项目亮点

- 支持自然语言驱动数据分析
- AI 自动规划分析工作流
- 多 Agent 分工协作
- 工具调用链路可追踪
- 自动生成图表和报告
- 支持任务历史和执行日志

### 面试时可以讲

- 为什么要把 Agent 拆成多个角色
- Planner Agent 如何避免乱调用工具
- 工具输入输出为什么要统一格式
- 工作流执行器如何处理失败
- 如何判断 AI 生成的分析结果是否可靠
- 如果数据很大，系统如何扩展
- 如果用户需求不清楚，Agent 如何追问

## 14. 推荐学习节奏

如果每天学习 2 到 3 小时，可以按 8 周推进。

### 第 1 周

- 学 pandas 基础
- 完成 CSV 数据概览脚本
- 输出简单统计报告

### 第 2 周

- 学 matplotlib / plotly
- 完成图表生成
- 生成 Markdown 报告

### 第 3 周

- 学 FastAPI
- 做文件上传接口
- 做分析任务接口

### 第 4 周

- 把分析能力拆成 tools
- 做工作流执行器
- 输出每一步日志

### 第 5 周

- 接入大模型 API
- 做 Planner Agent
- 让 AI 输出结构化步骤

### 第 6 周

- 拆分多 Agent
- 加入 Report Agent 和 Reviewer Agent
- 优化错误处理

### 第 7 周

- 做前端页面
- 展示上传、执行、日志、图表、报告

### 第 8 周

- 整理 README
- 补测试
- 录制演示视频
- 准备面试讲解稿

## 15. 最重要的学习原则

不要追求一开始就“智能”。

正确顺序是：

```text
先让程序稳定地做事
再让 AI 决定做什么
最后让多个 Agent 协作做事
```

也就是说：

1. 先写确定性的工具
2. 再写工作流执行器
3. 再让 LLM 规划工作流
4. 再升级成多 Agent

这样你的项目才不会变成“AI 看起来很厉害，但一运行就乱掉”的玩具。

## 16. 你最终应该掌握的能力

完成这个项目后，你应该能说清楚：

- 什么是 Agent
- Agent 和普通函数有什么区别
- Agent 如何调用工具
- Agent 如何规划任务
- 多 Agent 如何协作
- 工作流系统如何调度 Agent
- 如何把 AI 能力产品化
- 如何让 AI 系统可观察、可调试、可评估

这就是进入 AI Agent 行业最核心的一组能力。

## 17. 下一步行动

建议你的下一步不是马上写完整项目，而是先完成第一个小目标：

> 做一个命令行脚本，读取一个 CSV 文件，输出数据概览、基础统计、一张图和一份 Markdown 报告。

完成这个以后，再把它拆成工具，再接入 Agent。

这条路会比直接做“大型多 Agent 平台”稳得多，也更容易真正学会。

