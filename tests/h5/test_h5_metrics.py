# -*- coding: utf-8 -*-
"""H5-018 ~ H5-020 平台数据指标（3 条）"""
from __future__ import annotations

from support.ui import settle_network

import allure
import pytest

from config.settings import settings
from support.case_ids import case

pytestmark = [pytest.mark.homepage, pytest.mark.h5, pytest.mark.regression]

MODULE = "H5平台指标"
EXPECTED = [
    ("平台入驻企业", "2,860", "家"),
    ("在架商品SKU", "12,400", "个"),
    ("入库劳务人员", "38,600", "人"),
    ("累计成交订单", "56,200", "单"),
    ("平台AI工具", "128", "个"),
    ("生态合作伙伴", "200", "+"),
]


def _parse(items: list[dict]) -> list[tuple[str, str, str]]:
    out = []
    for it in items:
        parts = [p for p in it["t"].split("|") if p.strip()]
        if len(parts) >= 3:
            out.append((parts[0], parts[1], parts[2]))
    return out


@allure.story(MODULE)
@allure.title("H5-018 六项指标文案与排列")
@case("H5-018", module=MODULE, layer="spec")
def test_h5_metrics_content(h5) -> None:
    data = h5.metrics()
    assert data["found"], "未找到「智建生态 链通未来」指标区"

    parsed = _parse(data["items"])
    assert len(parsed) == 6, f"指标项数不对: {parsed}"
    assert parsed == EXPECTED, f"指标文案/数值不符:\n实际={parsed}\n期望={EXPECTED}"

    xs = sorted({i["box"][3] for i in data["items"]})
    ys = sorted({i["box"][2] for i in data["items"]})
    # 需求允许 2 列或 3 列；实测为 3 列 × 2 行
    assert len(xs) in (2, 3), f"指标列数既不是 2 也不是 3（x={xs}）"
    assert len(ys) * len(xs) == 6, f"网格不完整: {len(xs)} 列 × {len(ys)} 行"

    sizes = {(i["box"][0], i["box"][1]) for i in data["items"]}
    assert len(sizes) == 1, f"指标卡片尺寸不一致: {sizes}"


@allure.story(MODULE)
@allure.title("H5-019 数值格式与单位不断行")
@case("H5-019", module=MODULE, layer="spec")
def test_h5_metrics_format(h5) -> None:
    data = h5.metrics()
    parsed = _parse(data["items"])
    assert len(parsed) == 6, f"指标项数不对: {parsed}"

    import re
    for label, value, unit in parsed:
        assert re.fullmatch(r"\d{1,3}(,\d{3})*|\d+", value.replace(" ", "")), f"{label} 数值格式异常: {value}"
        if "," in value:
            head = value.split(",")[0]
            assert 1 <= len(head) <= 3, f"{label} 千分位异常: {value}"
        assert unit in ("家", "个", "人", "单", "+"), f"{label} 单位异常: {unit}"

    # 375 窄屏复核：无截断、单位仍与数值同卡
    h5.page.set_viewport_size({"width": 375, "height": 812})
    settle_network(h5.page)
    narrow = h5.metrics()
    narrow_parsed = _parse(narrow["items"])
    assert narrow_parsed == parsed, f"375 宽下指标文案被截断: {narrow_parsed}"
    probe = h5.overflow_probe()
    assert probe["scrollWidth"] <= 376, f"375 宽出现横向滚动: {probe}"


@allure.story(MODULE)
@allure.title("H5-020 指标与 PC 端一致")
@case("H5-020", module=MODULE, layer="code")
def test_h5_metrics_match_pc(h5) -> None:
    mobile = _parse(h5.metrics()["items"])
    assert len(mobile) == 6, f"H5 指标项数不对: {mobile}"

    pc_page = h5.page.context.browser.new_page(viewport={"width": 1920, "height": 1080})
    try:
        pc_page.goto(settings.base_url, wait_until="load", timeout=60000)
        settle_network(pc_page)
        pc = pc_page.evaluate(
            """() => {const sec = [...document.querySelectorAll('.platform-section')][0];
                if (!sec) return [];
                return [...sec.querySelectorAll('.metric-card, .platform-metric, div')]
                  .filter(e => /平台入驻企业|在架商品SKU|入库劳务人员|累计成交订单|平台AI工具|生态合作伙伴/.test(e.innerText || '')
                      && (e.innerText || '').length < 40)
                  .map(e => (e.innerText || '').replace(/\\n+/g, '|'));}"""
        )
    finally:
        pc_page.close()

    pc_pairs = []
    for t in pc:
        parts = [p for p in t.split("|") if p.strip()]
        if len(parts) >= 3:
            pc_pairs.append((parts[0], parts[1].replace(" ", ""), parts[2].replace(" ", "")))
    assert pc_pairs, f"PC 端未取到指标数据（原始: {pc[:3]}）"

    for label, value, unit in mobile:
        hit = [p for p in pc_pairs if p[0] == label]
        assert hit, f"PC 端缺指标「{label}」"
        assert hit[0][1] == value, f"「{label}」两端数值不一致: H5={value} PC={hit[0][1]}"
        assert hit[0][2].startswith(unit) or unit.startswith(hit[0][2]), \
            f"「{label}」单位不一致: H5={unit} PC={hit[0][2]}"

    allure.attach(f"H5={mobile}\nPC={pc_pairs}", name="两端指标", attachment_type=allure.attachment_type.TEXT)
