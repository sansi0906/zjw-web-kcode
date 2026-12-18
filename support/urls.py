# -*- coding: utf-8 -*-
"""站点 URL 拼接：页面对象与测试夹具共用同一套规则。"""
from __future__ import annotations

from config.settings import settings


def absolute_url(path: str = "", *, base_url: str | None = None) -> str:
    """把站点内路径拼到 base_url；已是绝对 URL 时原样返回。

    统一使用「去尾部斜杠 + 补一个斜杠 + 去头部斜杠」，
    避免 urljoin 在 base_url 带子路径但无尾斜杠时丢掉子路径。
    """
    raw = str(path or "").strip()
    if raw.startswith(("http://", "https://")):
        return raw
    base = (base_url if base_url is not None else settings.base_url).rstrip("/")
    return f"{base}/{raw.lstrip('/')}"
