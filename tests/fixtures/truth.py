# -*- coding: utf-8 -*-
"""只读真值 fixture。"""
from __future__ import annotations

import pytest

from support.truth import Truth


@pytest.fixture(scope="session")
def truth() -> Truth:
    adapter = Truth()
    try:
        adapter.ping()
    except Exception as exc:  # pragma: no cover - 环境不可用分支
        pytest.skip(f"只读真值库不可用: {exc}")
    return adapter
