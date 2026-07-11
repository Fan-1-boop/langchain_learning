"""Search Orchestrator 工具函数"""
from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlparse


def is_valid_url(url: str) -> bool:
    """检查是否为有效 URL"""
    try:
        result = urlparse(url)
        return all([result.scheme, result.netloc])
    except Exception:
        return False


def extract_domain(url: str) -> str:
    """从 URL 提取域名"""
    try:
        result = urlparse(url)
        return result.netloc
    except Exception:
        return ""


def is_primary_source_domain(domain: str) -> bool:
    """判断域名是否可能为一手来源"""
    primary_keywords = [
        "docs.", "documentation.", "api.", "dev.", "developer.",
        "official.", "blog.", "news.", "gov.", "edu.", "ac.",
        "github.", "gitlab.", "npmjs.", "pypi.",
    ]
    return any(keyword in domain for keyword in primary_keywords)


def clean_text(text: str) -> str:
    """简单的文本清洗"""
    if not text:
        return ""

    # 替换多种空白字符
    text = re.sub(r"\s+", " ", text)

    # 去除首尾空白
    text = text.strip()

    return text


def truncate_text(text: str, max_length: int, suffix: str = "...") -> str:
    """截断文本"""
    if len(text) <= max_length:
        return text
    return text[:max_length - len(suffix)] + suffix


def extract_date_from_text(text: str) -> str | None:
    """尝试从文本中提取日期"""
    # YYYY-MM-DD 或 YYYY/MM/DD
    date_patterns = [
        r"(\d{4}[-/]\d{1,2}[-/]\d{1,2})",
        r"(\d{1,2}[-/]\d{1,2}[-/]\d{4})",
    ]
    for pattern in date_patterns:
        match = re.search(pattern, text)
        if match:
            return match.group(1)
    return None
