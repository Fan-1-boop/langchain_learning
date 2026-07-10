# 知源 Web 版

知源的 Web 界面版本，提供友好的用户交互体验。

## 快速开始

### 前置要求

- Python 3.8+
- Node.js 18+
- npm 或 yarn

### 1. 安装后端依赖

```bash
cd zhiyuan
pip install -r requirements.txt
```

### 2. 配置环境变量

复制 `.env.example` 为 `.env` 并填入你的 API Key：

```bash
cp .env.example .env
# 编辑 .env 文件
```

### 3. 启动后端服务

```bash
cd web/backend
python main.py
```

后端服务将在 `http://localhost:8001` 启动，API 文档可以在 `http://localhost:8001/docs` 查看。

### 4. 安装前端依赖

新开一个终端窗口：

```bash
cd zhiyuan/web/frontend
npm install
```

### 5. 启动前端开发服务器

```bash
npm run dev
```

前端将在 `http://localhost:5173` 启动。

## 使用说明

### 主要功能

1. **聊天问答** - 在底部输入框中输入问题，系统会从知识库中搜索答案，如果没有相关内容会联网搜索。

2. **列出来源** - 查看知识库中已有的文档来源。

3. **添加文档** - 将 PDF、PPTX、MD、TXT 文件或在线 URL 添加到知识库。

4. **删除来源** - 从知识库中删除某个来源的全部内容。

5. **联网搜索** - 直接在网络上搜索相关信息。

6. **保存到知识库** - 当系统使用联网搜索回答时，可以将整理后的内容保存到知识库。

### 界面布局

- **左侧边栏** - 知识库管理和搜索工具的快捷按钮
- **右侧主区域** - 聊天对话区域
- **底部** - 问题输入框

## 技术栈

### 后端

- **FastAPI** - 现代、高性能的 Web 框架
- **Pydantic** - 数据验证和序列化
- **Uvicorn** - ASGI 服务器

### 前端

- **React 18** - UI 框架
- **TypeScript** - 类型安全
- **Vite** - 构建工具
- **Tailwind CSS** - 样式框架
- **TanStack Query** - 数据获取和状态管理
- **Lucide React** - 图标库

## 项目结构

```
zhiyuan/web/
├── backend/
│   ├── __init__.py
│   ├── main.py          # FastAPI 应用入口
│   ├── api.py           # API 路由
│   └── schemas.py       # Pydantic 模型
├── frontend/
│   ├── src/
│   │   ├── components/  # React 组件
│   │   ├── pages/       # 页面组件
│   │   ├── lib/         # 工具函数和 API 客户端
│   │   ├── types/       # TypeScript 类型定义
│   │   ├── App.tsx
│   │   ├── main.tsx
│   │   └── index.css
│   ├── index.html
│   ├── package.json
│   ├── vite.config.ts
│   ├── tailwind.config.js
│   └── ...
└── requirements.txt
```

## API 端点

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | /api/chat | 发送问题，获取答案 |
| GET | /api/kb/status | 获取知识库状态 |
| GET | /api/kb/sources | 列出所有来源 |
| POST | /api/kb/add | 添加文档来源 |
| DELETE | /api/kb/source/{source} | 删除来源 |
| POST | /api/kb/save-candidate | 保存候选内容 |
| POST | /api/web/search | 联网搜索 |
| GET | /api/health | 健康检查 |

## 开发

### 构建前端

```bash
cd zhiyuan/web/frontend
npm run build
```

### 后端开发模式

后端使用 `uvicorn` 的 reload 模式，代码修改后会自动重启。

## 注意事项

- Web 版复用了知源原有的核心逻辑，包括问答编排、知识库管理等
- Web 版暂不支持多用户会话
- 请确保后端服务在启动前已正确配置 API Key
