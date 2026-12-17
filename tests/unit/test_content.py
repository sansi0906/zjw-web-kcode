# -*- coding: utf-8 -*-
from __future__ import annotations

import pytest

from support.content import assert_items, assert_text, norm, same


def test_norm_ignores_whitespace_and_fullwidth_brackets() -> None:
    assert norm(" 建筑 学长（AI） ") == "建筑学长(AI)"
    assert norm("EVAI  建筑大师") == "EVAI建筑大师"


def test_same_uses_normalized_text() -> None:
    assert same("智能 建造", "智能建造")
    assert not same("智能建造", "智能建造平台")


def test_assert_items_accepts_same_text() -> None:
    assert_items(["课题", "成果"], ["课题 ", "成果"], "tab")


def test_content_drift_marks_xfail() -> None:
    with pytest.raises(pytest.xfail.Exception, match="CONTENT-DRIFT"):
        assert_text("现网新文案", "基线旧文案", "标题")
