# -*- coding: utf-8 -*-
"""生产只读模式的白名单匹配与请求闸门单测。"""
from __future__ import annotations

import pytest

from config.settings import settings
from tests.hooks import _matches_readonly
from tests.mixed.chain_support import ChainApi

pytestmark = pytest.mark.aux


@pytest.mark.parametrize(
    ("nodeid", "entry"),
    [
        ("tests/unit/test_x.py::test_a", "tests/unit"),
        ("tests/web/test_x.py::test_a", "tests/web/test_x.py"),
        ("tests/web/test_x.py::test_a[1]", "tests/web/test_x.py::test_a"),
        ("tests/web/test_x.py::test_a[1]", "tests/web/test_x.py::test_a[1]"),
    ],
)
def test_readonly_manifest_matching(nodeid: str, entry: str) -> None:
    assert _matches_readonly(nodeid, entry)


@pytest.mark.parametrize(
    ("nodeid", "entry"),
    [
        ("tests/mixed/test_x.py::test_a", "tests/web"),
        ("tests/web/test_x.py::test_ab", "tests/web/test_x.py::test_a"),
        ("tests/web/test_x.py::test_a", "tests/web/test_y.py"),
    ],
)
def test_readonly_manifest_rejects_non_matches(nodeid: str, entry: str) -> None:
    assert not _matches_readonly(nodeid, entry)


def test_chain_api_rejects_write_in_readonly(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "readonly", True)
    with pytest.raises(AssertionError, match="只读模式禁止 POST"):
        ChainApi().call("POST", "/gw/should-not-write")
