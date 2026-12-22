# -*- coding: utf-8 -*-
from __future__ import annotations

import pytest

from support.contract import (
    assert_changed,
    assert_count_range,
    assert_date,
    assert_price,
    assert_region,
)


def test_count_range_accepts_boundaries() -> None:
    assert_count_range(20, 20, 30, "列表")
    assert_count_range(30, 20, 30, "列表")


def test_count_range_rejects_out_of_range() -> None:
    with pytest.raises(AssertionError, match="条数越界"):
        assert_count_range(19, 20, 30, "列表")


def test_price_region_date_formats() -> None:
    assert_price("3820.0元/吨", "价格")
    assert_price("260元/平米", "价格")
    assert_price("¥260元/平米", "价格")
    assert_price("面议", "价格")
    assert_price("¥电联", "价格")
    assert_price("详情电话咨询", "价格")
    assert_region("天津市天津市静海区", "地区")
    assert_region("山东省菏泽市曹县", "地区")
    assert_date("12-17", "日期")
    assert_date("2026-12-17", "日期")


@pytest.mark.parametrize(
    ("func", "value", "label"),
    [
        (assert_price, "详情电话咨询啊", "价格"),
        (assert_region, "天津", "地区"),
        (assert_date, "2026/12/17", "日期"),
    ],
)
def test_bad_formats_raise(func, value: str, label: str) -> None:
    with pytest.raises(AssertionError):
        func(value, label)


def test_changed_rejects_same_list() -> None:
    with pytest.raises(AssertionError, match="列表集合完全一致"):
        assert_changed(["钢材", "水泥"], ["钢材", "水泥"], "筛选")
