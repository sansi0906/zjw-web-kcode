# -*- coding: utf-8 -*-
"""只读真值适配器的安全边界单测（不连库）。"""
from __future__ import annotations

import pytest

from support.truth import Truth

pytestmark = pytest.mark.aux


def test_truth_rejects_write_sql() -> None:
    with pytest.raises(ValueError, match="SELECT/WITH"):
        Truth().scalar("DELETE FROM enterprise_info")


def test_truth_rejects_unsafe_table_name() -> None:
    with pytest.raises(ValueError, match="非法表名"):
        Truth().table_count("enterprise_info; drop table x")
