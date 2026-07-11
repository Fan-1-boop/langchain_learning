"""Search Orchestrator Provider 封装"""
from __future__ import annotations

import re
from typing import Any

import requests

from qa.types import Reference


# =============================================================================
# Tavily Search Provider
# =============================================================================

class TavilySearchProvider:
    """Tavily 搜索封装"""

    def __init__(self, api_key: str):
        self.api_key = api_key
        self._client = None

    @property
    def client(self):
        if self._client is None:
            try:
                from tavily import TavilyClient
                self._client = TavilyClient(api_key=self.api_key)
            except ImportError:
                raise ImportError("tavily-python not installed. Run: pip install tavily-python")
        return self._client

    def search(
        self,
        query: str,
        max_results: int = 6,
        include_raw_content: bool = False,
    ) -> list[Reference]:
        """执行搜索，返回 Reference 列表"""
        try:
            response = self.client.search(
                query=query,
                max_results=max_results,
                include_raw_content=include_raw_content,
                search_depth="basic",
            )
            return self._parse_response(response)
        except Exception as e:
            print(f"[Tavily] 搜索失败: {e}")
            raise

    def _parse_response(self, response: dict[str, Any]) -> list[Reference]:
        """解析 Tavily 响应"""
        refs = []
        results = response.get("results", [])
        for item in results:
            refs.append(
                Reference(
                    title=item.get("title", ""),
                    url=item.get("url", ""),
                    snippet=item.get("content", item.get("snippet", "")),
                )
            )
        return refs


# =============================================================================
# Firecrawl Content Extractor (REST API)
# =============================================================================

class FirecrawlExtractor:
    """Firecrawl 正文提取器 (使用 REST API)"""

    FIRECRAWL_SCRAPE_URL = "https://api.firecrawl.dev/v2/scrape"

    def __init__(self, api_key: str):
        self.api_key = api_key

    def extract_markdown(self, url: str) -> str:
        """提取 Markdown 格式正文"""
        if not self.api_key:
            print(f"[Firecrawl] 未配置 API Key")
            return ""

        payload = {
            "url": url,
            "formats": ["markdown"],
            "onlyMainContent": True,
            "maxAge": 24 * 60 * 60 * 1000,  # 允许使用一天内的缓存
            "timeout": 60_000,
        }

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        try:
            response = requests.post(
                self.FIRECRAWL_SCRAPE_URL,
                headers=headers,
                json=payload,
                timeout=90,
            )
            response.raise_for_status()

            body = response.json()

            if not body.get("success"):
                print(f"[Firecrawl] 提取失败: {url} - {body.get('error', '未知错误')}")
                return ""

            data = body.get("data", {})
            return data.get("markdown", "")

        except requests.Timeout:
            print(f"[Firecrawl] 提取失败: {url} - 请求超时")
            return ""
        except requests.HTTPError as e:
            status_code = e.response.status_code if e.response else "unknown"
            error_text = e.response.text[:500] if e.response else str(e)
            print(f"[Firecrawl] 提取失败: {url} - HTTP {status_code}, {error_text}")
            return ""
        except requests.RequestException as e:
            print(f"[Firecrawl] 提取失败: {url} - 网络错误: {e}")
            return ""
        except Exception as e:
            print(f"[Firecrawl] 提取失败: {url} - {e}")
            return ""

    def clean_and_extract_relevant(
        self,
        raw_markdown: str,
        query: str,
        max_chars: int = 8000,
    ) -> str:
        """
        清洗 Markdown 并提取相关内容

        流程:
        1. 删除导航、页脚、广告、重复空行
        2. 按标题和段落切分
        3. 根据用户查询计算段落相关性
        4. 选择最相关段落
        5. 拼接到 max_chars 以内
        """
        if not raw_markdown:
            return ""

        # 步骤 1: 清洗
        cleaned = self._clean_markdown(raw_markdown)

        # 步骤 2: 切分
        chunks = self._split_by_headings_and_paragraphs(cleaned)

        # 步骤 3-5: 相关性筛选和拼接
        relevant_content = self._select_relevant_chunks(chunks, query, max_chars)

        return relevant_content

    def _clean_markdown(self, markdown: str) -> str:
        """清洗 Markdown：删除导航、页脚、广告、重复空行"""
        lines = markdown.split("\n")
        cleaned_lines = []

        # 常见噪音模式
        noise_patterns = [
            r"^\s*\[.*\]\s*$",  # 链接占位符
            r"^\s*\*\s*$",      # 分隔线
            r"^\s*[-=]+\s*$",  # 分隔线
            r"^\s*$",           # 空行（稍后去重）
        ]

        skip_until = None
        for line in lines:
            # 检测常见噪音区域开始
            lower_line = line.lower()
            if any(keyword in lower_line for keyword in [
                "table of contents", "toc", "目录",
                "about author", "作者简介",
                "cookie", "cookies",
                "disclaimer", "免责声明",
                "subscribe", "订阅",
                "related articles", "相关文章",
                "you may also like",
                "share this", "分享",
            ]):
                skip_until = lambda l: l.strip() == "" or l.startswith("#")
                continue

            if skip_until is not None:
                if skip_until(line):
                    skip_until = None
                continue

            # 过滤明显噪音行
            if any(re.match(pat, line) for pat in noise_patterns):
                continue

            cleaned_lines.append(line)

        # 去重连续空行
        result = []
        last_empty = False
        for line in cleaned_lines:
            is_empty = not line.strip()
            if is_empty and last_empty:
                continue
            result.append(line)
            last_empty = is_empty

        return "\n".join(result)

    def _split_by_headings_and_paragraphs(self, markdown: str) -> list[tuple[str, int]]:
        """按标题和段落切分，返回 (内容, 优先级)"""
        lines = markdown.split("\n")
        chunks = []
        current_chunk = []
        current_heading_level = 6  # 默认低优先级

        for line in lines:
            # 检测标题
            heading_match = re.match(r"^(#{1,6})\s+(.+)$", line)
            if heading_match:
                # 保存上一个 chunk
                if current_chunk:
                    chunks.append(("\n".join(current_chunk).strip(), current_heading_level))
                    current_chunk = []

                # 新标题
                current_heading_level = len(heading_match.group(1))
                current_chunk.append(line)
            else:
                current_chunk.append(line)

        # 保存最后一个 chunk
        if current_chunk:
            chunks.append(("\n".join(current_chunk).strip(), current_heading_level))

        return chunks

    def _select_relevant_chunks(
        self,
        chunks: list[tuple[str, int]],
        query: str,
        max_chars: int,
    ) -> str:
        """根据查询选择最相关的段落"""
        # 简单关键词相关性评分
        query_keywords = set(re.findall(r"\w+", query.lower()))

        scored_chunks = []
        for content, heading_level in chunks:
            if not content.strip():
                continue

            # 计算相关性分数
            score = 0.0

            # 标题优先级
            score += (7 - heading_level) * 0.5  # 标题越重要分数越高

            # 关键词匹配
            content_lower = content.lower()
            for keyword in query_keywords:
                if keyword in content_lower:
                    score += 1.0

            # 长度惩罚（太短可能没用，太长可能冗余）
            length = len(content)
            if length < 50:
                score -= 1.0
            elif length > 2000:
                score -= 0.5

            scored_chunks.append((score, content))

        # 按分数排序
        scored_chunks.sort(key=lambda x: x[0], reverse=True)

        # 选择直到达到 max_chars
        result = []
        total_chars = 0

        for score, content in scored_chunks:
            if total_chars + len(content) <= max_chars:
                result.append(content)
                total_chars += len(content)
            else:
                # 部分截取
                remaining = max_chars - total_chars
                if remaining > 100:  # 至少有意义的长度
                    result.append(content[:remaining] + "...")
                break

        return "\n\n".join(result)


# =============================================================================
# Cohere Rerank Provider
# =============================================================================

class CohereRerankProvider:
    """Cohere Rerank 封装"""

    def __init__(self, api_key: str):
        self.api_key = api_key
        self._client = None

    @property
    def client(self):
        if self._client is None:
            try:
                import cohere
                self._client = cohere.ClientV2(api_key=self.api_key)
            except ImportError:
                raise ImportError("cohere not installed. Run: pip install cohere")
        return self._client

    def rerank(
        self,
        query: str,
        documents: list[str],
        top_n: int | None = None,
    ) -> list[tuple[int, float]]:
        """
        重排文档

        返回: [(original_index, score), ...] 按分数降序排列
        """
        try:
            response = self.client.rerank(
                model="rerank-english-v3.0",  # 或根据需要选择
                query=query,
                documents=documents,
                top_n=top_n,
            )

            results = []
            for r in response.results:
                results.append((r.index, r.relevance_score))

            return results
        except Exception as e:
            print(f"[Cohere] 重排失败: {e}")
            # 返回原始顺序
            return [(i, 1.0) for i in range(len(documents))]
