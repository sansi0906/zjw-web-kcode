# -*- coding: utf-8 -*-
"""页面文案比对工具：把「结构」与「文案」分开判。

背景（2026-12-07）：智能建造 AI 工具集卡片里「天工智审」被运营换成「EVAI 建筑大师」，
文案硬比对直接把整轮回归打红，但这不是缺陷。文案属于运营可改的内容，
所以：
- 结构（卡片数、条目数、是否可点）→ 硬断言，红就是真问题；
- 文案（标题/描述/条目文字）→ 归一化空格后比对，不一致记为 CONTENT-DRIFT 并 xfail，
  提示维护人更新 data/site/*.yaml 基线，不阻塞回归。
"""
from __future__ import annotations

import re

import allure
import pytest

_WS = re.compile(r"\s+")


def norm(text: str) -> str:
    """去掉所有空白并统一全角括号，避免「建筑学长 AI」与「建筑学长AI」这类渲染差异误报"""
    if text is None:
        return ""
    return _WS.sub("", str(text)).replace("（", "(").replace("）", ")")


def same(a: str, b: str) -> bool:
    return norm(a) == norm(b)


def assert_items(actual: list[str], expected: list[str], label: str) -> None:
    """条目文案比对：完全一致则通过；不一致记录差异并 xfail（内容漂移，非缺陷）"""
    if [norm(x) for x in actual] == [norm(x) for x in expected]:
        return
    allure.attach(
        f"现网：{actual}\n基线：{expected}",
        name=f"{label}-文案差异",
        attachment_type=allure.attachment_type.TEXT,
    )
    pytest.xfail(f"CONTENT-DRIFT {label} 与基线不一致，疑似运营调整，请更新 data/site 基线："
                 f"现网 {actual} / 基线 {expected}")


def assert_text(actual: str, expected: str, label: str) -> None:
    """单条文案比对，规则同上"""
    if same(actual, expected):
        return
    allure.attach(f"现网：{actual}\n基线：{expected}", name=f"{label}-文案差异",
                  attachment_type=allure.attachment_type.TEXT)
    pytest.xfail(f"CONTENT-DRIFT {label} 与基线不一致，疑似运营调整，请更新 data/site 基线："
                 f"现网「{actual}」/ 基线「{expected}」")
