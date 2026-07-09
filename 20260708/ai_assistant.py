import json
import datetime
import os
import re
import uuid
import time
import asyncio
import logging
import requests  # 新增导入requests用于API调用
from typing import Optional, Dict, Any, List
from openai import OpenAI
from dotenv import load_dotenv
from .mongodb_knowledge_base import MongoDBKnowledgeBase

# 确保读取环境变量前 .env 已加载（不依赖 app.py 的导入/加载顺序）
load_dotenv()

# USE_LOCAL_AI = os.getenv('USE_LOCAL_AI', 'true').lower() == 'true'
DASHSCOPE_BASE_URL = os.getenv("API_URL", "")
DASHSCOPE_API_KEY =  os.getenv("API_KEY", "")

DASHSCOPE_MODEL = os.getenv("MODEL", "")

class SatelliteAIAssistant:
    def __init__(self, algorithms_map=None):
        self.context = []
        self.knowledge_base = MongoDBKnowledgeBase()
        self.dashscope_client = OpenAI(
            api_key=DASHSCOPE_API_KEY,
            base_url=DASHSCOPE_BASE_URL
        )
        self.dashscope_model = DASHSCOPE_MODEL
        logging.basicConfig(level=logging.INFO)
        self.logger = logging.getLogger(__name__)
        self.available_algorithms = algorithms_map

        # 加载平台知识文件（身份/布局/用法/算法清单），注入 system prompt
        self.platform_guide = self._load_platform_guide()

        # 工作流规划模板(支持并行)
        self.workflow_templates = {
            '故障诊断': {
                'description': '卫星故障检测和诊断',
                'steps': [
                    {'type': 'datareaderclassifier', 'purpose': '从卫星采集原始数据并分类'},
                    [
                        {'type': 'adataextractor', 'purpose': '提取A类数据'},
                        {'type': 'bdataextractor', 'purpose': '提取B类数据'},
                        {'type': 'cdataextractor', 'purpose': '提取C类数据'}
                    ],
                    {'type': 'datastandardization', 'purpose': '标准化数据格式'},
                    [
                        {'type': 'anomalydetection', 'purpose': '检测异常模式'},
                        {'type': 'trendanalysis', 'purpose': '分析数据趋势'}
                    ],
                    {'type': 'genericreportgenerator', 'purpose': '生成诊断报告'}
                ]
            },
            '性能评估': {
                'description': '卫星系统性能全面评估',
                'steps': [
                    {'type': 'datareaderclassifier', 'purpose': '从卫星采集原始数据并分类'},
                    [
                        {'type': 'adataextractor', 'purpose': '提取A类数据'},
                        {'type': 'bdataextractor', 'purpose': '提取B类数据'},
                        {'type': 'cdataextractor', 'purpose': '提取C类数据'}
                    ],
                    {'type': 'datastandardization', 'purpose': '统一数据标准'},
                    [
                        {'type': 'statisticalsummaryanalyzer', 'purpose': '统计分析'},
                        {'type': 'performanceevaluation', 'purpose': '性能评估'}
                    ],
                    {'type': 'genericreportgenerator', 'purpose': '生成评估报告'}
                ]
            },
            '趋势分析': {
                'description': '长期数据趋势分析',
                'steps': [
                    {'type': 'datareaderclassifier', 'purpose': '从卫星采集原始数据并分类'},
                    [
                        {'type': 'adataextractor', 'purpose': '提取A类数据'},
                        {'type': 'bdataextractor', 'purpose': '提取B类数据'},
                        {'type': 'cdataextractor', 'purpose': '提取C类数据'}
                    ],
                    {'type': 'datastandardization', 'purpose': '数据标准化'},
                    {'type': 'trendanalysis', 'purpose': '分析变化趋势'},
                    {'type': 'genericreportgenerator', 'purpose': '生成趋势报告'}
                ]
            },
            '综合分析': {
                'description': '多维度综合分析',
                'steps': [
                    {'type': 'datareaderclassifier', 'purpose': '从卫星采集原始数据并分类'},
                    [
                        {'type': 'adataextractor', 'purpose': '提取A类数据'},
                        {'type': 'bdataextractor', 'purpose': '提取B类数据'},
                        {'type': 'cdataextractor', 'purpose': '提取C类数据'}
                    ],
                    {'type': 'datastandardization', 'purpose': '数据标准化处理'},
                    [
                        {'type': 'trendanalysis', 'purpose': '分析数据趋势'},
                        {'type': 'correlationanalysis', 'purpose': '分析参数相关性'},
                        {'type': 'anomalydetection', 'purpose': '检测异常模式'}
                    ],
                    {'type': 'genericreportgenerator', 'purpose': '生成综合分析报告'}
                ]
            }
        }




        print("大模型初始化成功！")

    def get_knowledge_base_info(self, query_type: str = "all") -> Dict[str, Any]:
        """
        获取知识库信息的接口，供AI助手在对话中调用
        """
        try:
            # 获取可用算法信息
            algorithms_info = {}
            for algo_id, algo_info in self.available_algorithms.items():
                algorithms_info[algo_id] = {
                    'name': algo_info['name'],
                    'description': algo_info['description'],
                    'category': algo_info['category']
                }
            
            # 获取知识库中的工作流模式
            patterns_info = []
            if query_type in ["all", "patterns"]:
                # 从真正的知识库中查询工作流模式
                patterns_info = self.knowledge_base.search_workflow_patterns(None, limit=10)
            
            # 构建返回信息
            result = {
                "algorithms": algorithms_info,
                "patterns": patterns_info,
                "timestamp": datetime.datetime.now().isoformat()
            }
            
            return result
            
        except Exception as e:
            self.logger.error(f"获取知识库信息失败: {e}")
            # 降级到默认数据
            default_patterns = [
                {
                    "title": "GEO卫星故障诊断工作流",
                    "description": "针对地球同步轨道卫星的故障检测和诊断最佳实践",
                    "success_rate": 0.92
                },
                {
                    "title": "LEO卫星性能优化工作流",
                    "description": "低轨道卫星性能监控和优化分析流程",
                    "success_rate": 0.88
                }
            ]
            return {
                "algorithms": algorithms_info if 'algorithms_info' in locals() else {},
                "patterns": default_patterns,
                "error": str(e),
                "timestamp": datetime.datetime.now().isoformat()
            }

    def _call_external_api_service(self, user_message: str, satellite_info: Optional[Dict],
                                  workflow_info: Optional[str]) -> str:
        """使用DashScope API流式调用生成响应"""
        # 构建系统提示词
        system_prompt = self._build_system_prompt(satellite_info, workflow_info)

        # 构建消息列表
        messages = [
            {"role": "system", "content": system_prompt}
        ]

        # 添加上下文历史
        if self.context:
            recent_context = self.context[-6:]  # 最近3轮对话
            for context_msg in recent_context:
                if context_msg.startswith("用户:"):
                    messages.append({"role": "user", "content": context_msg[3:].strip()})
                elif context_msg.startswith("助手:"):
                    messages.append({"role": "assistant", "content": context_msg[3:].strip()})

        # 添加当前用户消息
        messages.append({"role": "user", "content": user_message})

        try:
            # 使用DashScope OpenAI客户端发起流式请求
            self.logger.info(f"正在调用DashScope API（流式），模型: {self.dashscope_model}")
            
            completion = self.dashscope_client.chat.completions.create(
                model=self.dashscope_model,
                messages=messages,
                temperature=0.7,
                max_tokens=2000,
                stream=True,
            )

            # 处理流式响应，收集所有片段
            content_parts = []
            reasoning_parts = []

            for chunk in completion:
                if chunk.choices:
                    delta = chunk.choices[0].delta
                    content = delta.content or ""
                    reasoning = getattr(delta, 'reasoning_content', '') or ""
                    if content:
                        content_parts.append(content)
                    if reasoning:
                        reasoning_parts.append(reasoning)

            # 优先使用 content（最终答案），为空则回退到 reasoning_content
            ai_response = "".join(content_parts)
            if not ai_response and reasoning_parts:
                ai_response = "".join(reasoning_parts)
                self.logger.info("使用 reasoning_content 作为响应（推理模型）")

            ai_response = self._clean_response_format(ai_response)
            self._update_context(user_message, ai_response)
            return ai_response

        except Exception as e:
            error_msg = f"API调用失败: {str(e)}"
            self.logger.error(error_msg)
            return f"API调用失败: {error_msg}"

    def stream_external_api_service(self, user_message: str, satellite_info: Optional[Dict] = None,
                                    workflow_info: Optional[str] = None):
        """流式生成：逐 chunk 产出 reasoning/content 增量事件（供 SSE 逐字推送）。

        yield 的事件 dict 形如：
            {'type': 'reasoning', 'delta': '...'}   思考增量
            {'type': 'content',   'delta': '...'}   答案增量
            {'type': 'done',      'answer': '...'}   结束，带完整答案
            {'type': 'error',     'message': '...'}  出错
        """
        # 构建系统提示词
        system_prompt = self._build_system_prompt(satellite_info, workflow_info)
        messages = [{"role": "system", "content": system_prompt}]

        # 添加上下文历史（最近3轮对话）
        if self.context:
            for context_msg in self.context[-6:]:
                if context_msg.startswith("用户:"):
                    messages.append({"role": "user", "content": context_msg[3:].strip()})
                elif context_msg.startswith("助手:"):
                    messages.append({"role": "assistant", "content": context_msg[3:].strip()})

        # 添加当前用户消息
        messages.append({"role": "user", "content": user_message})

        # 带重试的流式调用：连接抖动时自动退避重连（仅在尚未产出任何 chunk 时重试，避免重复输出）
        max_retries = 3
        last_error = None
        for attempt in range(max_retries):
            content_parts = []
            reasoning_parts = []
            emitted = False           # 本次尝试是否已 yield 过增量
            try:
                self.logger.info(f"正在流式调用DashScope API（第{attempt+1}次），模型: {self.dashscope_model}")
                completion = self.dashscope_client.chat.completions.create(
                    model=self.dashscope_model,
                    messages=messages,
                    temperature=0.7,
                    max_tokens=2000,
                    stream=True,
                )

                for chunk in completion:
                    if not chunk.choices:
                        continue
                    delta = chunk.choices[0].delta
                    reasoning = getattr(delta, 'reasoning_content', '') or ""
                    content = delta.content or ""
                    if reasoning:
                        reasoning_parts.append(reasoning)
                        emitted = True
                        yield {'type': 'reasoning', 'delta': reasoning}
                    if content:
                        content_parts.append(content)
                        emitted = True
                        yield {'type': 'content', 'delta': content}

                # 优先用 content（最终答案），为空则回退到 reasoning（推理模型）
                answer = "".join(content_parts)
                if not answer and reasoning_parts:
                    answer = "".join(reasoning_parts)
                    self.logger.info("使用 reasoning_content 作为响应（推理模型）")

                answer = self._clean_response_format(answer)   # 仅清洗答案，思考原样透传
                self._update_context(user_message, answer)      # 仅答案进上下文
                yield {'type': 'done', 'answer': answer}
                return

            except Exception as e:
                last_error = e
                self.logger.error(f"流式API调用失败（第{attempt+1}次）: {e}")
                if emitted:
                    # 已经吐出部分内容，不能重试（会重复），直接结束
                    yield {'type': 'error', 'message': f'生成中断: {str(e)}'}
                    return
                if attempt < max_retries - 1:
                    yield {'type': 'status', 'message': f'连接不稳定，正在重试（{attempt+2}/{max_retries}）…'}
                    time.sleep(1.5 * (attempt + 1))   # 退避
                    continue

        # 所有重试均失败
        yield {'type': 'error', 'message': f'API调用失败，请稍后重试: {str(last_error)}'}




    async def _simulate_thinking_process(self, user_input: str, satellite_info: Dict) -> List[Dict[str, Any]]:
        """模拟大模型思考过程 - 增强并行分支考虑"""
        # 检测并行机会
        parallel_opportunities = self.detect_parallel_opportunities(user_input)
        thinking_steps = [
            f"分析用户需求: '{user_input}'",
            f"识别目标卫星: {satellite_info.get('name', '未知卫星')}",
            "解析关键分析需求...",
            "评估可用分析算法...",
            "确定数据预处理需求...",
        ]

        # 添加并行机会检测结果
        thinking_steps.extend(parallel_opportunities)

        thinking_steps.extend([
            "设计并行分析策略...",
            "选择分析步骤顺序...",
            "规划报告生成策略...",
            "验证工作流逻辑完整性..."
        ])

        # 模拟逐步思考过程
        process_with_delay = []
        for i, step in enumerate(thinking_steps):
            process_with_delay.append({
                "step": i + 1,
                "content": step,
                "timestamp": datetime.datetime.now().isoformat(),
                "type": "thinking"
            })
            await asyncio.sleep(0.3)  # 模拟思考时间

        return process_with_delay


    def generate_response(self, user_message: str, satellite_info: Optional[Dict] = None,
                          workflow_info: Optional[str] = None) -> str:
        """生成AI响应 - 简单命令本地处理，其余调用外部API"""
        if self._should_use_local_response(user_message):
            return self._generate_local_response(user_message, satellite_info, workflow_info)

        try:
            return self._call_external_api_service(user_message, satellite_info, workflow_info)
        except Exception as e:
            self.logger.error(f"API调用失败: {e}")
            return self._generate_local_response(user_message, satellite_info, workflow_info, api_failed=True)



    def _should_use_local_response(self, user_message: str) -> bool:
        """判断是否使用本地回复（简单命令）"""
        simple_commands = ['清空', '重置', '帮助', '说明', '你好', '您好', 'hello', 'hi', '谢谢']
        user_msg_lower = user_message.lower()
        return any(cmd in user_msg_lower for cmd in simple_commands)

    def _generate_local_response(self, user_message: str, satellite_info: Optional[Dict],
                                 workflow_info: Optional[str], api_failed: bool = False) -> str:
        """生成本地回复"""
        user_msg_lower = user_message.lower()

        if any(word in user_msg_lower for word in ['清空', '重置']):
            self.context = []
            return "对话历史已清空。请问有什么可以帮助您的？"

        elif any(word in user_msg_lower for word in ['帮助', '说明']):
            return self._get_help_message()

        elif any(word in user_msg_lower for word in ['你好', '您好', 'hello', 'hi']):
            if api_failed:
                return "您好！我是卫星数据分析AI助手（当前使用本地模式）。我可以帮助您分析卫星数据、解释分析结果。"
            return "您好！我是基于大模型的卫星数据分析AI助手。我可以帮助您分析卫星数据、解释分析结果并提供专业建议。"

        elif any(word in user_msg_lower for word in ['谢谢', 'thank']):
            return "不客气！如果您有任何其他关于卫星数据分析的问题，请随时问我。"

        elif api_failed:
            return "我目前无法连接到AI服务，但可以为您提供基本的卫星数据分析指导。请检查网络连接或稍后重试。"

        else:
            return self._get_context_aware_response(user_message, satellite_info, workflow_info)



    def _load_platform_guide(self) -> str:
        """加载平台知识文件（knowledge/platform_guide.md），失败则返回空串、不阻断启动。"""
        try:
            guide_path = os.path.join(os.path.dirname(__file__), '..', 'knowledge', 'platform_guide.md')
            with open(guide_path, 'r', encoding='utf-8') as f:
                content = f.read().strip()
            self.logger.info(f"✅ 已加载平台知识文件，共 {len(content)} 字符")
            return content
        except Exception as e:
            self.logger.warning(f"⚠️ 平台知识文件加载失败（将使用默认 prompt）: {e}")
            return ""

    def _load_authoring_guide(self) -> str:
        """加载算法生成规范（knowledge/skill_authoring_guide.md）。"""
        try:
            path = os.path.join(os.path.dirname(__file__), '..', 'knowledge', 'skill_authoring_guide.md')
            with open(path, 'r', encoding='utf-8') as f:
                return f.read().strip()
        except Exception as e:
            self.logger.warning(f"⚠️ 算法生成规范加载失败: {e}")
            return ""

    @staticmethod
    def _extract_code(text: str) -> str:
        """从 LLM 回复里抽取纯 Python 代码（去掉 markdown ``` 包裹）。"""
        if not text:
            return ""
        # 优先匹配 ```python ... ``` 代码块
        m = re.search(r'```(?:python)?\s*(.*?)```', text, re.DOTALL)
        if m:
            return m.group(1).strip()
        return text.strip()

    def _call_llm_plain(self, system_prompt: str, user_prompt: str, max_tokens: int = 3000) -> str:
        """非流式调用大模型，返回完整文本（用于代码生成/适配，不需要逐字流式）。"""
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
        completion = self.dashscope_client.chat.completions.create(
            model=self.dashscope_model,
            messages=messages,
            temperature=0.3,          # 代码生成用低温更稳定
            max_tokens=max_tokens,
            stream=False,
        )
        msg = completion.choices[0].message
        content = msg.content or ""
        if not content:
            content = getattr(msg, 'reasoning_content', '') or ""
        return content

    def generate_skill(self, description: str) -> dict:
        """根据自然语言需求生成一个算法节点 .py 源码（继承 BaseSkill）。

        返回 {status, source, error}。仅生成，不落盘。
        """
        guide = self._load_authoring_guide()
        algos = self._get_algorithms_description()
        system_prompt = (
            "你是一个卫星数据分析算法代码生成器。请严格按照下面的《算法节点生成规范》"
            "生成一个继承 BaseSkill 的 Python 算法类。只输出完整的 Python 代码（用 ```python 代码块包裹），"
            "不要任何额外解释。\n\n"
            f"【算法节点生成规范】\n{guide}\n\n"
            f"【平台现有算法（供参考，避免重复）】\n{algos}"
        )
        user_prompt = f"请生成一个算法节点，需求如下：\n{description}"
        try:
            raw = self._call_llm_plain(system_prompt, user_prompt)
            code = self._extract_code(raw)
            if not code or 'BaseSkill' not in code:
                return {"status": "error", "source": code,
                        "error": "生成结果未继承 BaseSkill，请重试或调整需求描述"}
            return {"status": "success", "source": code, "error": None}
        except Exception as e:
            self.logger.error(f"generate_skill 失败: {e}")
            return {"status": "error", "source": "", "error": f"生成失败: {str(e)}"}

    def adapt_skill_with_ai(self, source: str) -> str:
        """供 skill_adapter 的 AI 兜底：把用户代码包装成 BaseSkill 子类，返回包装后源码。"""
        guide = self._load_authoring_guide()
        system_prompt = (
            "你是一个代码适配器。下面给你一段用户的算法代码，请在不改动其核心逻辑的前提下，"
            "把它包装成一个继承 BaseSkill 的算法类（可保留原代码并在外面加 wrapper 类）。"
            "严格遵守《算法节点生成规范》。只输出完整 Python 代码（用 ```python 包裹），不要解释。\n\n"
            f"【算法节点生成规范】\n{guide}"
        )
        user_prompt = f"请适配以下用户代码：\n```python\n{source}\n```"
        raw = self._call_llm_plain(system_prompt, user_prompt)
        return self._extract_code(raw)

    def _build_system_prompt(self, satellite_info: Optional[Dict], workflow_info: Optional[str]) -> str:
        """构建系统提示词，包含可用算法信息"""
        # 获取知识库信息
        knowledge_info = self.get_knowledge_base_info("patterns")
        
        # 构建算法描述
        algorithms_description = self._get_algorithms_description()
        
        # 构建知识库信息描述
        knowledge_context = ""
        if knowledge_info.get("patterns"):
            knowledge_context = "\n参考以下成功模式：\n"
            for pattern in knowledge_info["patterns"]:
                knowledge_context += f"- {pattern['title']} (成功率: {pattern['success_rate'] * 100:.1f}%): {pattern['description']}\n"

        base_prompt = f"""你是一个专业的卫星数据分析AI助手。请用简洁明了、对话式的语言回答问题。

重要要求：
1. 回答要简短，控制在3-5句话内
2. 使用日常对话语言，避免学术论文风格
3. 不要使用任何Markdown格式
4. 如果有多个要点，用"首先/其次/最后"连接
5. 先给出结论或核心建议，再简要说明理由

你可以使用以下算法模块来构建工作流：

{algorithms_description}

{knowledge_context}

当用户询问工作流设计时，请基于上述可用算法和知识库中的成功模式给出具体建议，说明应该使用哪些算法以及它们的作用顺序。

优秀回答示例：
"对于风云四号的故障诊断，我建议使用数据采集获取遥测数据，然后进行异常检测找出问题，最后用性能评估分析影响程度。您可以在右侧拖拽这些算法到工作区。"

请确保回答专业但易懂，直接解决用户问题。"""

        # 平台知识（身份/布局/用法）放在最前面，作为权威依据
        if self.platform_guide:
            base_prompt = self.platform_guide + "\n\n---\n\n" + base_prompt

        # 上下文信息
        context_parts = []
        if satellite_info:
            context_parts.append(f"卫星：{satellite_info.get('name')}")
        if workflow_info:
            context_parts.append(f"工作流：{workflow_info}")

        context_info = "当前上下文：" + "，".join(context_parts) if context_parts else "通用咨询"

        return base_prompt + "\n\n" + context_info


    def _get_algorithms_description(self) -> str:
        """获取算法模块的描述信息"""
        description = "可用算法模块：\n"

        # 按类别分组
        categories = {}
        for algo_id, algo_info in self.available_algorithms.items():
            category = algo_info['category']
            if category not in categories:
                categories[category] = []
            categories[category].append((algo_id, algo_info))

        # 按类别输出
        for category, algorithms in categories.items():
            description += f"\n{category}：\n"
            for algo_id, algo_info in algorithms:
                description += f"- {algo_info['name']}（{algo_id}）：{algo_info['description']}\n"

        return description

    def _clean_response_format(self, response: str) -> str:
        """清理回复中的Markdown格式"""
        # 移除Markdown标题
        response = re.sub(r'#+\s*', '', response)
        # 移除粗体标记
        response = re.sub(r'\*\*(.*?)\*\*', r'\1', response)
        # 移除斜体标记
        response = re.sub(r'\*(.*?)\*', r'\1', response)
        # 移除列表标记但保留内容
        response = re.sub(r'^\s*[-*•]\s*', '', response, flags=re.MULTILINE)
        # 确保段落之间有适当的间距
        response = re.sub(r'\n\s*\n\s*\n', '\n\n', response)

        return response.strip()

    def _update_context(self, user_message: str, ai_response: str):
        """更新对话上下文"""
        self.context.append(f"用户: {user_message}")
        self.context.append(f"助手: {ai_response}")

        # 保持上下文长度（最多10轮对话）
        if len(self.context) > 20:  # 10轮对话（每轮2条消息）
            self.context = self.context[-20:]

    def _get_help_message(self) -> str:
        """获取帮助信息"""
        algorithms_desc = self._get_algorithms_description()

        return f"""🚀 卫星数据分析AI助手帮助指南

我可以帮助您设计卫星数据分析工作流，使用以下算法：

{algorithms_desc}

使用方法：
1. 选择左侧卫星列表中的卫星
2. 告诉我您的分析需求
3. 我会推荐合适的工作流设计
4. 您可以在右侧拖拽算法到工作区
5. 连接算法节点并运行分析

随时告诉我您的分析需求，我会推荐合适的算法组合！"""

    def _get_context_aware_response(self, user_message: str, satellite_info: Optional[Dict],
                                    workflow_info: Optional[str]) -> str:
        """根据上下文生成智能回复"""
        if satellite_info:
            sat_name = satellite_info.get('name', '该卫星')
            return f"关于{sat_name}的数据分析问题，我可以推荐合适的工作流设计。请告诉我您的具体分析目标，比如故障诊断、性能评估或趋势分析。"

        return "要设计数据分析工作流，请先选择卫星并告诉我您的分析目标。我可以推荐合适的算法组合和流程顺序。"

    async def plan_workflow_with_thinking(self, user_input: str, satellite_info: Dict) -> Dict[str, Any]:
        """大模型规划工作流并返回思考过程 - 支持并行分支"""
        # 思考过程模拟保持不变
        thinking_process = await self._simulate_thinking_process(user_input, satellite_info)

        # === 使用本地AI生成工作流计划 ===
        workflow_plan = await self._generate_workflow_with_local_ai(user_input, satellite_info)

        # 并行分支说明逻辑保持不变
        if workflow_plan.get('has_parallel_branches'):
            thinking_process.append({
                "step": len(thinking_process) + 1,
                "content": "设计并行分析分支以提高效率",
                "timestamp": datetime.datetime.now().isoformat(),
                "type": "parallel_design"
            })

        return {
            "thinking_process": thinking_process,
            "workflow_plan": workflow_plan,
            "user_input": user_input,
            "satellite_info": satellite_info
        }

    def _call_external_api_for_workflow(self, system_prompt: str, user_message: str, satellite_info: Optional[Dict]) -> str:
        """使用API流式调用生成工作流（仅收集content，不使用reasoning_content避免干扰JSON解析）"""
        try:
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message}
            ]

            self.logger.info(f"正在调用API生成工作流（流式），模型: {self.dashscope_model}")

            completion = self.dashscope_client.chat.completions.create(
                model=self.dashscope_model,
                messages=messages,
                temperature=0.1,   # 极低温度确保JSON输出稳定
                max_tokens=4096,   # 提高上限，推理模型需要更多token
                stream=True,
            )

            # 只收集 content，不使用 reasoning_content（推理过程会干扰JSON解析）
            content_parts = []

            for chunk in completion:
                if chunk.choices:
                    content = chunk.choices[0].delta.content or ""
                    if content:
                        content_parts.append(content)

            ai_response = "".join(content_parts)

            # 如果 content 为空，说明推理模型把 token 全花在思考上了
            # 返回空字符串，让调用方回退到模板
            if not ai_response:
                self.logger.warning("工作流生成: content为空，推理模型可能未输出JSON，将回退到模板")

            ai_response = self._clean_response_format(ai_response)
            return ai_response

        except Exception as e:
            error_msg = f"DashScope API调用失败: {str(e)}"
            self.logger.error(error_msg)
            return ""




    async def _generate_workflow_with_local_ai(self, analysis_request: str, satellite_info: Dict) -> Dict[str, Any]:
        """使用外部API生成工作流，限制只能使用现有节点类型"""
        try:
            # 从知识库获取相关模式
            satellite_type = satellite_info.get('type', '通用')
            patterns = self.knowledge_base.search_workflow_patterns(satellite_type, limit=10)

            # 构建可用算法列表描述
            algorithms_description = "重要限制：你只能使用以下现有的节点类型来设计工作流：\n\n"
            for algo_id, algo_info in self.available_algorithms.items():
                # 过滤掉不应在工作流中使用的节点类型
                if algo_info['name'] not in ["DataCollectionAgent", "ComprehensiveReport"]:
                    algorithms_description += f"- {algo_id}: {algo_info['name']} ({algo_info['description']})\n"

            # 构建增强提示词，严格限制节点类型
            knowledge_context = ""
            if patterns:
                knowledge_context = "\n参考以下成功模式：\n"
                for pattern in patterns:
                    knowledge_context += f"- {pattern['title']} (成功率: {pattern['success_rate'] * 100:.1f}%): {pattern['description']}\n"

            system_prompt =  f"""你是一个卫星数据分析专家，需要根据用户请求设计工作流。

【关键指令】直接输出纯JSON，严禁输出任何思考过程、分析推理、解释说明或Markdown代码块。回复的第一个字符必须是花括号，不要用```json```包裹。只输出JSON对象，不要任何其他文字。

用户请求: {analysis_request}
目标卫星: {satellite_info.get('name')} ({satellite_type})
{knowledge_context}

{algorithms_description}

重要约束：工作流必须遵循以下固定结构：
1. 起始节点必须是datareaderclassifier（数据读取和分类）
2. 第二个步骤必须是数据提取节点，可以是ADataExtractor、BDataExtractor、CDataExtractor中的一种或多种并行
3. 数据标准化(datastandardization)节点必须在数据提取节点之后
4. 所有分析节点最后必须连接到GenericReportGenerator（报告生成节点）

请设计一个符合上述约束的工作流，可以包含并行分支。必须严格使用上述节点类型。

返回JSON格式：
{{
    "workflow_type": "工作流类型",
    "description": "工作流描述",
    "steps": [
        {{"type": "datareaderclassifier", "purpose": "从卫星采集原始数据并分类"}},
        [
            {{"type": "adataextractor", "purpose": "提取A类数据"}},
            {{"type": "bdataextractor", "purpose": "提取B类数据"}},
            {{"type": "cdataextractor", "purpose": "提取C类数据"}}
        ],
        {{"type": "datastandardization", "purpose": "标准化数据格式"}},
        [
            {{"type": "anomalydetection", "purpose": "检测异常模式"}},
            {{"type": "trendanalysis", "purpose": "分析数据趋势"}}
        ],
        {{"type": "genericreportgenerator", "purpose": "生成分析报告"}}
    ]
}}

注意：
1. 起始节点必须是datareaderclassifier
2. 第二层可以包含adataextractor、bdataextractor、cdataextractor中的任意组合（至少有一个）
3. datastandardization节点应在提取器节点之后
4. 最后节点必须是genericreportgenerator
5. 所有分析节点必须连接到最后的报告节点
6. 直接输出JSON，不要任何额外文字"""


            # 使用专门的API调用方法
            user_message = f"请根据以上要求生成工作流设计：{analysis_request}"
            response = self._call_external_api_for_workflow(system_prompt, user_message, satellite_info)
            print("===========================AI相应======================")
            print(response)
            if response:
                # JSON解析逻辑
                import re
                json_match = re.search(r'\{.*\}', response, re.DOTALL)
                if json_match:
                    workflow_design = json.loads(json_match.group())
                    # 验证节点类型
                    validated_workflow = self._validate_workflow_node_types(workflow_design)
                    print("===========================验证结果======================")
                    print(validated_workflow)
                    return self._convert_design_to_workflow(validated_workflow, satellite_info)
                else:
                    # 回退到模板
                    return self._generate_workflow_from_template('综合分析', satellite_info)
            else:
                # 回退到模板
                return self._generate_workflow_from_template('综合分析', satellite_info)

        except Exception as e:
            # 错误回退逻辑
            return self._generate_workflow_from_template('综合分析', satellite_info)


    def _validate_workflow_node_types(self, workflow_design: Dict) -> Dict:
        """验证工作流节点类型 - 确保起始节点为DataReaderClassifier，第二级为提取器节点"""
        validated_design = workflow_design.copy()
        
        # 确保有steps字段
        if 'steps' not in validated_design:
            validated_design['steps'] = []
        
        steps = validated_design['steps']
        
        # 确保第一个节点是datareaderclassifier
        if steps:
            if isinstance(steps[0], dict):
                if steps[0].get('type') != 'datareaderclassifier':
                    steps[0]['type'] = 'datareaderclassifier'
                    steps[0]['purpose'] = '从卫星采集原始数据并分类'
            elif isinstance(steps[0], list):
                # 如果第一个是列表，插入一个datareaderclassifier节点
                steps.insert(0, {'type': 'datareaderclassifier', 'purpose': '从卫星采集原始数据并分类'})
        else:
            # 如果steps为空，添加默认起始节点
            steps.append({'type': 'datareaderclassifier', 'purpose': '从卫星采集原始数据并分类'})
        
        # 检查第二步是否为提取器节点（A、B、C中至少一种）
        if len(steps) > 1:
            second_step = steps[1]
            extractor_types = ['adataextractor', 'bdataextractor', 'cdataextractor']
            
            # 检查是否已有提取器节点
            has_extractor = False
            
            if isinstance(second_step, list):
                # 第二步是并行分支，检查是否包含提取器
                for item in second_step:
                    if isinstance(item, dict) and item.get('type') in extractor_types:
                        has_extractor = True
                        break
            elif isinstance(second_step, dict) and second_step.get('type') in extractor_types:
                # 第二步是单个节点，检查是否为提取器
                has_extractor = True
            
            if not has_extractor:
                # 如果没有提取器节点，在第二步添加默认提取器
                steps.insert(1, [
                    {'type': 'adataextractor', 'purpose': '提取A类数据'},
                    {'type': 'bdataextractor', 'purpose': '提取B类数据'},
                    {'type': 'cdataextractor', 'purpose': '提取C类数据'}
                ])
        else:
            # 如果第二步不存在，添加提取器节点
            steps.append([
                {'type': 'adataextractor', 'purpose': '提取A类数据'},
                {'type': 'bdataextractor', 'purpose': '提取B类数据'},
                {'type': 'cdataextractor', 'purpose': '提取C类数据'}
            ])
        
        # 确保datastandardization在提取器之后（不在第二步）
        # 检查datastandardization的位置
        standardization_found = False
        standardization_step = None
        standardization_index = -1
        
        for i, step in enumerate(steps):
            if isinstance(step, dict) and step.get('type') == 'datastandardization':
                standardization_found = True
                standardization_step = step
                standardization_index = i
                break
            elif isinstance(step, list):
                # 检查列表中的元素
                for j, item in enumerate(step):
                    if isinstance(item, dict) and item.get('type') == 'datastandardization':
                        standardization_found = True
                        standardization_step = item
                        # 移除原位置的datastandardization
                        steps[i].pop(j)
                        
                        # 在第二步之后重新插入
                        steps.insert(2, {'type': 'datastandardization', 'purpose': '数据标准化处理'})
                        break
        
        # 如果在第二步发现了datastandardization，将其移到后面
        if standardization_found and standardization_index == 1:
            # 从原来位置移除
            if isinstance(steps[1], dict) and steps[1].get('type') == 'datastandardization':
                removed_step = steps.pop(1)
                # 插入到第二步之后（即在提取器步骤之后）
                steps.insert(2, removed_step)
            elif isinstance(steps[1], list):
                # 特殊情况处理
                steps.insert(2, {'type': 'datastandardization', 'purpose': '数据标准化处理'})
        
        # 另一种情况：如果datastandardization不在正确位置，找到并重新定位
        # 遍历所有步骤寻找datastandardization
        for i in range(len(steps)):
            if isinstance(steps[i], dict) and steps[i].get('type') == 'datastandardization' and i == 1:
                # 如果datastandardization在第二步（索引为1），则移动它
                ds_step = steps.pop(i)
                # 确保它在提取器之后，插入到第2个位置（索引为2）
                if len(steps) > 1:  # 确保至少有两个步骤
                    steps.insert(2, ds_step)
                else:
                    steps.append(ds_step)  # 如果不够位置，则放到末尾
        
        validated_design['steps'] = steps
        return validated_design


    def _find_fallback_node_type(self, node: Dict) -> Optional[str]:
        """为无效节点类型找到最接近的替代类型"""
        node_name = node.get('name', '').lower()
        node_desc = node.get('description', '').lower()

        # 基于名称和描述的启发式匹配
        if any(keyword in node_name or keyword in node_desc
               for keyword in ['数据', '采集', '收集']):
            return 'data-analysis'
        elif any(keyword in node_name or keyword in node_desc
                 for keyword in ['标准', '归一', '预处理']):
            return 'data-standardization'
        elif any(keyword in node_name or keyword in node_desc
                 for keyword in ['趋势', '变化', '长期']):
            return 'trend-analysis'
        elif any(keyword in node_name or keyword in node_desc
                 for keyword in ['相关', '关联', '关系']):
            return 'correlation-analysis'
        elif any(keyword in node_name or keyword in node_desc
                 for keyword in ['异常', '故障', '问题']):
            return 'anomaly-detection'
        elif any(keyword in node_name or keyword in node_desc
                 for keyword in ['性能', '评估', '效能']):
            return 'performance-evaluation'
        elif any(keyword in node_name or keyword in node_desc
                 for keyword in ['报告', '总结', '输出']):
            return 'report-daily'

        return 'data-analysis'  # 默认回退




    def _determine_workflow_type(self, analysis_request: str) -> str:
        """确定最适合的工作流类型"""
        request_lower = analysis_request.lower()

        if any(word in request_lower for word in ['故障', '异常', '问题', '错误', 'diagnos', 'fault']):
            return '故障诊断'
        elif any(word in request_lower for word in ['性能', '效能', '评估', 'performance', 'evaluat']):
            return '性能评估'
        elif any(word in request_lower for word in ['趋势', '变化', '长期', 'trend', 'pattern']):
            return '趋势分析'
        elif any(word in request_lower for word in ['健康', '状态', '监测', 'health', 'status']):
            return '健康监测'
        else:
            return '通用分析'

    def _generate_workflow_from_template(self, workflow_type: str, satellite_info: Dict) -> Dict[str, Any]:
        """基于模板生成工作流 - 支持并行分支"""
        template = self.workflow_templates[workflow_type]

        nodes = []
        connections = []
        node_id_counter = 0

        # 生成节点ID的辅助函数
        def generate_node_id():
            nonlocal node_id_counter
            node_id_counter += 1
            return f"node{node_id_counter}"

        # 递归处理步骤，支持嵌套的并行分支
        def process_steps(steps, parent_node_id=None, level=0, branch_index=0):
            nonlocal nodes, connections

            for i, step in enumerate(steps):
                if isinstance(step, list):
                    # 这是一个并行分支
                    branch_nodes = []
                    for j, branch_step in enumerate(step):
                        node_id = generate_node_id()
                        nodes.append({
                            'id': node_id,
                            'type': branch_step['type'],
                            'name': self.available_algorithms[branch_step['type']]['name'],
                            'description': branch_step['purpose'],
                            'status': 'pending',
                            'position': {
                                'x': 300 + level * 200 + 100,
                                'y': 100 + j * 80 - (len(step) - 1) * 40  # 垂直居中分布
                            }
                        })
                        branch_nodes.append(node_id)

                        # 从父节点连接到这个分支节点
                        if parent_node_id:
                            connections.append({
                                'id': f"conn_{parent_node_id}_{node_id}",
                                'source': parent_node_id,
                                'target': node_id,
                                'type': 'parallel',
                                'branch_index': j
                            })

                    # 处理并行分支后的步骤
                    if i + 1 < len(steps) and not isinstance(steps[i + 1], list):
                        next_step = steps[i + 1]
                        next_node_id = generate_node_id()
                        nodes.append({
                            'id': next_node_id,
                            'type': next_step['type'],
                            'name': self.available_algorithms[next_step['type']]['name'],
                            'description': next_step['purpose'],
                            'status': 'pending',
                            'position': {'x': 300 + (level + 1) * 200, 'y': 100}
                        })

                        # 从所有分支节点连接到下一个节点
                        for branch_node_id in branch_nodes:
                            connections.append({
                                'id': f"conn_{branch_node_id}_{next_node_id}",
                                'source': branch_node_id,
                                'target': next_node_id,
                                'type': 'sequential'
                            })

                        # 继续处理后续步骤
                        if i + 2 < len(steps):
                            process_steps(steps[i + 2:], next_node_id, level + 2)

                else:
                    # 普通顺序步骤
                    node_id = generate_node_id()
                    nodes.append({
                        'id': node_id,
                        'type': step['type'],
                        'name': self.available_algorithms[step['type']]['name'],
                        'description': step['purpose'],
                        'status': 'pending',
                        'position': {'x': 100 + level * 200, 'y': 100}
                    })

                    # 连接到前一个节点
                    if parent_node_id:
                        connections.append({
                            'id': f"conn_{parent_node_id}_{node_id}",
                            'source': parent_node_id,
                            'target': node_id,
                            'type': 'sequential'
                        })

                    parent_node_id = node_id
                    level += 1

        # 开始处理步骤
        process_steps(template['steps'])

        return {
            'workflow_type': workflow_type,
            'description': template['description'],
            'nodes': nodes,
            'connections': connections,
            'total_steps': len(nodes),
            'satellite_info': satellite_info,
            'has_parallel_branches': any(isinstance(step, list) for step in template['steps'])
        }


    def _convert_design_to_workflow(self, workflow_design: Dict, satellite_info: Dict) -> Dict[str, Any]:
        """将AI设计的工作流转换为标准格式 - 强制遵守连接规则"""
        nodes = []
        connections = []
        node_id_counter = 0
        
        # 节点ID映射
        node_id_map = {}
        
        def generate_node_id(step_type, index=0):
            nonlocal node_id_counter
            node_id_counter += 1
            # 生成易读的节点ID
            base_name = step_type.replace('extractor', '').replace('classifier', '')
            return f"{base_name}_{node_id_counter}"
        
        # 第一步：创建DataReaderClassifier节点
        start_node_id = generate_node_id('datareaderclassifier')
        nodes.append({
            'id': start_node_id,
            'type': 'datareaderclassifier',
            'name': '数据读取分类器',
            'description': '从卫星采集原始数据并分类',
            'status': 'pending',
            'position': {'x': 100, 'y': 200}
        })
        node_id_map['datareaderclassifier'] = start_node_id
        
        # 第二步：创建三个数据提取节点
        extractor_types = ['adataextractor', 'bdataextractor', 'cdataextractor']
        extractor_nodes = []
        extractor_descriptions = {
            'adataextractor': '提取A类数据',
            'bdataextractor': '提取B类数据', 
            'cdataextractor': '提取C类数据'
        }
        
        for i, ext_type in enumerate(extractor_types):
            ext_node_id = generate_node_id(ext_type, i)
            nodes.append({
                'id': ext_node_id,
                'type': ext_type,
                'name': f'{ext_type.replace("extractor", "")}数据提取器',
                'description': extractor_descriptions.get(ext_type, '数据提取'),
                'status': 'pending',
                'position': {'x': 300, 'y': 100 + i * 100}
            })
            extractor_nodes.append(ext_node_id)
            node_id_map[ext_type] = ext_node_id
            
            # 连接DataReaderClassifier到数据提取器
            connections.append({
                'id': f"conn_{start_node_id}_{ext_node_id}",
                'source': start_node_id,
                'target': ext_node_id,
                'type': 'sequential'
            })
        
        # 处理后续步骤
        steps = workflow_design.get('steps', [])
        current_parents = extractor_nodes.copy()  # 所有提取器都可以作为后续节点的父节点
        last_level_nodes = extractor_nodes.copy()
        level = 2  # 从第三级开始（第一级：datareaderclassifier，第二级：extractors）
        
        # 跳过前两个步骤（datareaderclassifier和extractors），因为我们已经手动创建了
        processed_steps = 0
        
        for step in steps:
            if processed_steps < 2:
                processed_steps += 1
                continue
                
            if isinstance(step, list):
                # 并行分支
                branch_nodes = []
                for j, branch_step in enumerate(step):
                    if not isinstance(branch_step, dict):
                        continue
                        
                    step_type = branch_step.get('type', 'datastandardization')
                    step_purpose = branch_step.get('purpose', '数据处理')
                    
                    node_id = generate_node_id(step_type, j)
                    
                    # 获取节点名称
                    node_name = step_type
                    if step_type in self.available_algorithms:
                        node_name = self.available_algorithms[step_type].get('name', step_type)
                    
                    nodes.append({
                        'id': node_id,
                        'type': step_type,
                        'name': node_name,
                        'description': step_purpose,
                        'status': 'pending',
                        'position': {'x': 100 + level * 200, 'y': 100 + j * 80}
                    })
                    branch_nodes.append(node_id)
                    
                    # 从所有上一级节点连接到这个分支节点
                    for parent_id in last_level_nodes:
                        connections.append({
                            'id': f"conn_{parent_id}_{node_id}",
                            'source': parent_id,
                            'target': node_id,
                            'type': 'parallel' if len(last_level_nodes) > 1 else 'sequential'
                        })
                
                last_level_nodes = branch_nodes
                current_parents = branch_nodes
                
            elif isinstance(step, dict):
                step_type = step.get('type', 'datastandardization')
                step_purpose = step.get('purpose', '数据处理')
                
                # 如果是报告节点，确保只有一个
                if step_type == 'genericreportgenerator':
                    # 检查是否已存在报告节点
                    report_node = next((n for n in nodes if n['type'] == 'genericreportgenerator'), None)
                    if report_node:
                        node_id = report_node['id']
                    else:
                        node_id = generate_node_id(step_type)
                        nodes.append({
                            'id': node_id,
                            'type': step_type,
                            'name': '报告生成器',
                            'description': step_purpose,
                            'status': 'pending',
                            'position': {'x': 100 + level * 200, 'y': 200}
                        })
                else:
                    node_id = generate_node_id(step_type)
                    
                    node_name = step_type
                    if step_type in self.available_algorithms:
                        node_name = self.available_algorithms[step_type].get('name', step_type)
                    
                    nodes.append({
                        'id': node_id,
                        'type': step_type,
                        'name': node_name,
                        'description': step_purpose,
                        'status': 'pending',
                        'position': {'x': 100 + level * 200, 'y': 200}
                    })
                
                # 从所有上一级节点连接到这个节点
                for parent_id in last_level_nodes:
                    connections.append({
                        'id': f"conn_{parent_id}_{node_id}",
                        'source': parent_id,
                        'target': node_id,
                        'type': 'sequential'
                    })
                
                last_level_nodes = [node_id]
                current_parents = [node_id]
            
            level += 1
        
        # 确保最后一个节点是报告生成器
        last_node_types = [n['type'] for n in nodes if n['id'] in last_level_nodes]
        if 'genericreportgenerator' not in last_node_types:
            # 添加报告节点
            report_node_id = generate_node_id('genericreportgenerator')
            nodes.append({
                'id': report_node_id,
                'type': 'genericreportgenerator',
                'name': '报告生成器',
                'description': '生成分析报告',
                'status': 'pending',
                'position': {'x': 100 + level * 200, 'y': 200}
            })
            
            # 连接所有最后的节点到报告节点
            for parent_id in last_level_nodes:
                connections.append({
                    'id': f"conn_{parent_id}_{report_node_id}",
                    'source': parent_id,
                    'target': report_node_id,
                    'type': 'sequential'
                })
        
        return {
            'workflow_type': workflow_design.get('workflow_type', '自定义分析'),
            'description': workflow_design.get('description', 'AI生成的并行工作流'),
            'nodes': nodes,
            'connections': connections,
            'total_steps': len(nodes),
            'satellite_info': satellite_info,
            'has_parallel_branches': any(isinstance(step, list) for step in steps)
        }



    async def get_thinking_process(self, user_input: str, satellite_info: Dict) -> List[Dict[str, Any]]:
        """获取大模型思考过程（用于实时显示）"""
        return await self._simulate_thinking_process(user_input, satellite_info)

    def detect_parallel_opportunities(self, analysis_request: str) -> List[str]:
        """检测分析请求中的并行机会"""
        request_lower = analysis_request.lower()
        opportunities = []

        if any(word in request_lower for word in ['全面', '综合', '多维度', '多个', '各种']):
            opportunities.append("检测到全面分析需求，适合使用并行分支")

        if any(word in request_lower for word in ['同时', '并行', '一起', '都']):
            opportunities.append("用户明确要求并行分析")

        if len(opportunities) > 0:
            return opportunities
        else:
            return ["根据分析复杂度评估并行机会"]

    # def _load_algorithms_from_app(self) -> Dict[str, Dict]:
    #     """从app.py中加载已定义的算法信息"""
    #     try:
    #         # 从app.py中获取ALGORITHMS映射
    #         import sys
    #         import os
    #         # 获取app.py的绝对路径
    #         app_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'app.py')
    #         # 从app.py中导入ALGORITHMS
    #         import importlib.util
    #         spec = importlib.util.spec_from_file_location("app", app_path)
    #         app_module = importlib.util.module_from_spec(spec)
    #         spec.loader.exec_module(app_module)
            
    #         # 获取ALGORITHMS映射
    #         algorithms_map = getattr(app_module, 'ALGORITHMS', {})
            
    #         # 构建算法信息字典
    #         algorithms_info = {}
    #         for algo_type, algo_class in algorithms_map.items():
    #             # 获取类的基本信息
    #             class_name = algo_class.__name__
                
    #             # 获取类的文档字符串作为描述
    #             description = getattr(algo_class, '__doc__', f'算法: {class_name}')
    #             if not description:
    #                 description = f'算法: {class_name}'
                
    #             # 简单分类处理（可以根据实际需要调整）
    #             category = '数据分析'
    #             if 'Analysis' in class_name or 'Analyzer' in class_name:
    #                 category = '分析算法'
    #             elif 'Report' in class_name or 'Report' in class_name:
    #                 category = '报告生成'
    #             elif 'Data' in class_name or 'Collector' in class_name:
    #                 category = '数据采集'
    #             elif 'Standardization' in class_name or 'Processing' in class_name:
    #                 category = '数据处理'
    #             elif 'Detection' in class_name or 'Anomaly' in class_name:
    #                 category = '异常检测'
    #             elif 'Evaluation' in class_name or 'Performance' in class_name:
    #                 category = '性能评估'
    #             elif 'Trend' in class_name:
    #                 category = '趋势分析'
    #             elif 'Correlation' in class_name:
    #                 category = '相关性分析'
                
    #             # 存储算法信息
    #             algorithms_info[algo_type] = {
    #                 'name': class_name,
    #                 'description': description,
    #                 'category': category
    #             }
            
    #         return algorithms_info
            
    #     except Exception as e:
    #         print(f"从app.py加载算法信息失败: {e}")
    #         # 返回一个默认的算法信息字典
    #         return {
    #             'data-analysis': {
    #                 'name': 'DataCollectionAgent',
    #                 'description': '数据采集算法',
    #                 'category': '数据采集'
    #             },
    #             'data-standardization': {
    #                 'name': 'DataStandardization',
    #                 'description': '数据标准化算法',
    #                 'category': '数据处理'
    #             }
    #         }

    # def _call_deepseek_api(self, user_message: str, satellite_info: Optional[Dict],
    #                        workflow_info: Optional[str]) -> str:
    #     """使用OpenAI SDK调用DeepSeek API"""
    #     # 构建系统提示词
    #     system_prompt = self._build_system_prompt(satellite_info, workflow_info)
    #
    #     # 构建消息列表
    #     messages = [
    #         {"role": "system", "content": system_prompt}
    #     ]
    #
    #     # 添加上下文历史
    #     if self.context:
    #         recent_context = self.context[-6:]  # 最近3轮对话
    #         for context_msg in recent_context:
    #             if context_msg.startswith("用户:"):
    #                 messages.append({"role": "user", "content": context_msg[3:].strip()})
    #             elif context_msg.startswith("助手:"):
    #                 messages.append({"role": "assistant", "content": context_msg[3:].strip()})
    #
    #     # 添加当前用户消息
    #     messages.append({"role": "user", "content": user_message})
    #
    #     try:
    #         # 使用OpenAI SDK调用API
    #         response = self.client.chat.completions.create(
    #             model=self.model,
    #             messages=messages,
    #             temperature=0.7,
    #             max_tokens=2000,
    #             stream=False
    #         )
    #
    #         # 提取回复内容
    #         ai_response = response.choices[0].message.content
    #         # 清理格式
    #         ai_response = self._clean_response_format(ai_response)
    #         # 更新上下文
    #         self._update_context(user_message, ai_response)
    #         return ai_response
    #
    #     except Exception as e:
    #         if "rate limit" in str(e).lower():
    #             raise Exception("API调用频率限制，请稍后重试")
    #         elif "authentication" in str(e).lower():
    #             raise Exception("API密钥无效，请检查配置")
    #         elif "timeout" in str(e).lower():
    #             raise Exception("API请求超时，请检查网络连接")
    #         else:
    #             raise Exception(f"API调用失败: {str(e)}")


    # def _generate_custom_workflow(self, analysis_request: str, satellite_info: Dict) -> Dict[str, Any]:
    #     """为自定义请求生成工作流支持并行"""
    #     # 使用AI分析请求并生成定制化工作流
    #     system_prompt = """你是一个卫星数据分析专家，需要根据用户的分析请求设计包含并行分支的工作流。
    #
    #     请分析用户请求，设计一个包含3-6个步骤的工作流。对于复杂分析，可以使用并行分支来提高效率。
    #
    #     可用算法：
    #     - data-analysis (数据采集): 获取卫星遥测数据
    #     - data-standardization (数据标准化): 标准化数据格式
    #     - trend-analysis (趋势分析): 分析数据变化趋势
    #     - correlation-analysis (相关性分析): 分析参数相关性
    #     - anomaly-detection (异常检测): 检测异常模式
    #     - performance-evaluation (性能评估): 评估系统性能
    #     - report-daily (日常报告): 生成日常运行报告
    #     - report-anomaly (异常报告): 生成异常分析报告
    #
    #     并行分支设计原则：
    #     1. 数据标准化后可以并行执行多个分析任务
    #     2. 相似的分析任务（如趋势分析和相关性分析）可以并行
    #     3. 报告生成节点应该接收所有相关分析节点的输出
    #
    #     请以JSON格式返回工作流设计，支持并行分支：
    #
    #     {
    #         "workflow_type": "工作流类型",
    #         "description": "工作流描述",
    #         "steps": [
    #             {"type": "data-analysis", "purpose": "数据采集"},
    #             {"type": "data-standardization", "purpose": "数据标准化"},
    #             [
    #                 {"type": "trend-analysis", "purpose": "趋势分析"},
    #                 {"type": "correlation-analysis", "purpose": "相关性分析"}
    #             ],
    #             {"type": "report-daily", "purpose": "生成报告"}
    #         ]
    #     }
    #
    #     对于并行分支，使用数组表示可以同时执行的任务。"""
    #
    #     messages = [
    #         {"role": "system", "content": system_prompt},
    #         {"role": "user", "content": f"分析请求: {analysis_request}\n卫星信息: {satellite_info}"}
    #     ]
    #
    #     try:
    #         response = self.client.chat.completions.create(
    #             model=self.model,
    #             messages=messages,
    #             temperature=0.3,
    #             max_tokens=1500,
    #             stream=False
    #         )
    #
    #         ai_response = response.choices[0].message.content
    #         # 解析AI返回的JSON
    #         import re
    #         json_match = re.search(r'\{.*\}', ai_response, re.DOTALL)
    #         if json_match:
    #             workflow_design = json.loads(json_match.group())
    #             return self._convert_design_to_workflow(workflow_design, satellite_info)
    #         else:
    #             # 如果无法解析JSON，使用默认的并行工作流
    #             return self._generate_workflow_from_template('综合分析', satellite_info)
    #
    #     except Exception as e:
    #         print(f"AI工作流生成失败: {e}")
    #         # 失败时回退到并行工作流模板
    #         return self._generate_workflow_from_template('综合分析', satellite_info)
    #
    #
    #
    # def analyze_and_plan_workflow(self, analysis_request: str, satellite_info: Dict) -> Dict[str, Any]:
    #     """分析用户请求并规划工作流"""
    #     # 首先使用AI分析最适合的工作流类型
    #     workflow_type = self._determine_workflow_type(analysis_request)
    #
    #     # 基于工作流类型生成具体计划
    #     if workflow_type in self.workflow_templates:
    #         return self._generate_workflow_from_template(workflow_type, satellite_info)
    #     else:
    #         return self._generate_custom_workflow(analysis_request, satellite_info)
