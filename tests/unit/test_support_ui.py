# -*- coding: utf-8 -*-
from __future__ import annotations

import pytest

from support.ui import wait_until


def test_wait_until_returns_when_predicate_true() -> None:
    wait_until(lambda: True, timeout=50, interval=10)


def test_wait_until_raises_with_description() -> None:
    with pytest.raises(AssertionError, match="条件未满足"):
        wait_until(lambda: False, timeout=50, interval=10)
