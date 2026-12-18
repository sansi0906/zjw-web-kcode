# -*- coding: utf-8 -*-
"""跳过原因分类：统一 xfail 与“前提/环境跳过”的判定口径。

Allure 的 statusDetails.message 会随版本变化（XFAL/ XFailed / pytest.xfail），
单靠字符串匹配很脆弱。新结果优先读 `bug_id` 标签；旧结果再回退到消息前缀。
"""
from __future__ import annotations

from typing import Any


def classify_skip(status_details: dict[str, Any] | None, labels: dict[str, Any] | None = None) -> str:
    """返回 ``xfail`` 或 ``precondition``。

    - ``labels`` 中存在 ``bug_id``：一定是已知缺陷转的 xfail；
    - 否则兼容旧 Allure 结果的 ``XFAIL`` / ``XFailed`` / ``pytest.xfail`` 前缀；
    - 其余跳过一律视为前提/环境条件不满足。
    """
    if (labels or {}).get("bug_id"):
        return "xfail"

    message = ((status_details or {}).get("message") or "")
    if (
        "XFAIL" in message
        or message.startswith("XFailed")
        or "pytest.xfail" in message
        or "reason: 已知缺陷" in message
    ):
        return "xfail"
    return "precondition"
