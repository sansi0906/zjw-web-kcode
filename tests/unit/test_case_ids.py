# -*- coding: utf-8 -*-
from __future__ import annotations

from types import SimpleNamespace

import pytest

from support.case_ids import CASE_ID_RE, apply_case_ids, case, case_seq


def test_case_id_pattern_accepts_supported_prefixes() -> None:
    for cid in ("WEB-001", "H5-999", "SUP-W-001", "IC-H-012", "PERM-003", "PUB-001", "SEC-010"):
        assert CASE_ID_RE.fullmatch(cid), cid


def test_case_id_pattern_rejects_bad_shapes() -> None:
    for cid in ("WEB-01", "web-001", "SUP-X-001", "PERM-01", "BUG-001"):
        assert not CASE_ID_RE.fullmatch(cid), cid


def test_case_decorator_sets_attributes() -> None:
    @case("WEB-001", module="首页", layer="spec", note="只读")
    def sample() -> None:
        """示例"""

    assert sample._case_id == "WEB-001"
    assert sample._case_layer == "spec"
    assert sample.__doc__ is not None and "只读" in sample.__doc__


def test_case_decorator_rejects_invalid_id() -> None:
    with pytest.raises(AssertionError):
        case("WEB-1")


def test_case_seq_and_apply_case_ids_use_param_index() -> None:
    @case_seq(["WEB-001", "WEB-002"], module="首页")
    def sample(value: int) -> None:
        pass

    item = SimpleNamespace(
        function=sample,
        callspec=SimpleNamespace(indices={"value": 1}, params={"value": 1}),
        user_properties=[],
        nodeid="tests/web/test_sample.py::sample[1]",
    )
    hit, missing = apply_case_ids([item])
    assert hit == 1
    assert missing == []
    assert ("case_id", "WEB-002") in item.user_properties


def test_apply_case_ids_reports_missing() -> None:
    def sample() -> None:
        pass

    item = SimpleNamespace(
        function=sample,
        callspec=None,
        user_properties=[],
        nodeid="tests/web/test_sample.py::sample",
    )
    hit, missing = apply_case_ids([item])
    assert hit == 0
    assert missing == [item.nodeid]
