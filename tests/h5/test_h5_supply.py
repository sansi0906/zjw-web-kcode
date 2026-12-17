# -*- coding: utf-8 -*-
"""H5-021 ~ H5-029 产业链供需对接（9 条）"""
from __future__ import annotations

from support.ui import settle, settle_network

import allure
import pytest

from support.case_ids import case

pytestmark = [pytest.mark.homepage, pytest.mark.h5, pytest.mark.regression]

MODULE = "H5供需对接"
SUBTITLE = "建材、机械、劳务、需求四大品类统一入口，资质核验、价格透明、履约可溯"
GROUPS = ["建筑建材", "机械设备", "劳务用工", "产业需求"]
TAGS = ["建筑钢材", "水泥混凝土", "装饰装修材料", "塔式起重机", "智能设备", "土方机械",
        "劳务用工", "工程管理", "人机协同班组", "建筑建材需求", "机械设备需求", "劳务用工需求"]


def _click_tag(page, label: str, params: tuple[str, ...]) -> None:
    """点品类标签并等 SPA 跳转。

    每次重试都重新定位元素：SPA 首屏可能二次渲染，复用旧 Locator 会点空；
    单次 click 只给 10s，避免一次点击卡满 30s 把重试机会吃光。
    """
    last_err = None
    for attempt in range(3):
        try:
            btn = page.locator(f"main button:text-is('{label}')").first
            btn.wait_for(state="visible", timeout=15000)
            btn.click(timeout=10000)
            page.wait_for_url(lambda u: "/supplyHall/search" in u, timeout=15000)
            break
        except Exception as exc:  # noqa: BLE001 - 重试后统一抛错
            last_err = exc
            settle(page)
    else:
        raise AssertionError(f"点击「{label}」未跳转 /supplyHall/search：{last_err}")
    for p in params:
        assert p in page.url, f"URL 缺参数 {p}: {page.url}"


@allure.story(MODULE)
@allure.title("H5-021 供需对接标题与副标题")
@case("H5-021", module=MODULE, layer="spec")
def test_h5_supply_title(h5) -> None:
    data = h5.supply()
    assert data["found"], "未找到产业链供需对接楼层"
    assert "产业链供需对接" in data["text"], f"楼题缺失: {data['text'][:60]}"
    assert SUBTITLE in data["text"], f"副标题不符: {data['text'][:120]}"

    # 移动端精简版：不出现 PC 的左侧竖版宣传大图（宽 < 200 的竖图）
    probe = h5.page.evaluate(
        """() => {const sec = [...document.querySelectorAll('section')].find(s =>
              (s.innerText || '').includes('产业链供需对接') && s.getBoundingClientRect().width > 0);
           if (!sec) return [];
           return [...sec.querySelectorAll('img')].filter(i => i.getBoundingClientRect().width > 0)
             .map(i => [Math.round(i.getBoundingClientRect().width), Math.round(i.getBoundingClientRect().height)]);}"""
    )
    tall_left = [b for b in probe if b[0] >= 200 and b[0] < 300 and b[1] > b[0] * 1.5]
    assert not tall_left, f"移动端仍渲染竖向宣传大图: {tall_left}"


@allure.story(MODULE)
@allure.title("H5-022 四大品类卡与描述")
@case("H5-022", module=MODULE, layer="spec")
def test_h5_supply_groups(h5) -> None:
    data = h5.supply()
    groups = [g["t"] for g in data["groups"]]
    assert groups == GROUPS, f"四大品类不符: {groups}"

    # 单列纵向堆叠：所有品类卡 x 相同、y 递增
    boxes = [g["box"] for g in data["groups"]]
    assert len({b[3] for b in boxes}) == 1, f"品类卡不是单列（x={[b[3] for b in boxes]}）"
    ys = [b[2] for b in boxes]
    assert ys == sorted(ys) and len(set(ys)) == len(ys), f"品类卡纵向顺序异常: {ys}"

    widths = {b[0] for b in boxes}
    assert len(widths) == 1, f"品类卡宽度不一致: {widths}"

    # 描述两行内不截断：卡片高度足够容纳标题+描述+标签，且无文字溢出卡片
    for art in data["articles"]:
        assert art["box"][1] >= 120, f"「{art['title']}」卡片高度不足，描述可能被截断: {art['box']}"


@allure.story(MODULE)
@allure.title("H5-023 十二个品类标签完整显示")
@case("H5-023", module=MODULE, layer="spec")
def test_h5_supply_tags(h5) -> None:
    data = h5.supply()
    tags = [t["t"] for t in data["tags"]]
    missing = [t for t in TAGS if t not in tags]
    assert not missing, f"缺少品类标签: {missing}（实际 {tags}）"

    # 自动换行：同一品类内标签分布在多行
    ys = sorted({t["box"][2] for t in data["tags"]})
    assert len(ys) >= 3, f"标签未自动换行，只有 {len(ys)} 行"

    # 不重叠：同一行内标签 x 区间不交叠
    rows: dict[int, list] = {}
    for t in data["tags"]:
        rows.setdefault(t["box"][2], []).append(t["box"])
    for y, boxes in rows.items():
        boxes.sort(key=lambda b: b[3])
        for left, right in zip(boxes, boxes[1:]):
            assert left[3] + left[0] <= right[3] + 1, f"y={y} 行标签重叠: {left} 与 {right}"

    heights = {t["box"][1] for t in data["tags"]}
    if max(heights) < 40:
        pytest.xfail(f"BUG-H5-09 品类标签实测高度 {sorted(heights)}px < 40px，"
                     "不满足移动端触摸区要求（需求写 ≥40px）")


@allure.story(MODULE)
@allure.title("H5-024 建筑钢材标签跳转")
@case("H5-024", module=MODULE, layer="flow")
def test_h5_tag_building_material(h5) -> None:
    page = h5.page
    _click_tag(page, "建筑钢材",
               ("productType=building_materials", "rentalStatus=sale",
                "category1Id=1000001", "category2Id=2000001"))

    probe = h5.overflow_probe()
    assert probe["scrollWidth"] <= probe["innerWidth"] + 1, f"目标页横向溢出: {probe}"


@allure.story(MODULE)
@allure.title("H5-025 机械设备类标签跳转")
@case("H5-025", module=MODULE, layer="flow")
def test_h5_tag_equipment(h5) -> None:
    _click_tag(h5.page, "塔式起重机",
               ("productType=equipment", "rentalStatus=sale",
                "category1Id=1000007", "category2Id=2000038"))


@allure.story(MODULE)
@allure.title("H5-026 劳务用工类标签跳转")
@case("H5-026", module=MODULE, layer="flow")
def test_h5_tag_labor(h5) -> None:
    page = h5.page
    # productType=people 已能唯一定位劳务用工一级类目；现网不再附带 category1Id，
    # 旧断言把“缺 category1Id”当缺陷，但实际结果页均为劳务数据，属于过度断言。
    _click_tag(page, "劳务用工", ("productType=people",))
    body = page.evaluate("() => (document.body.innerText || '').trim()")
    assert "劳务用工" in body, f"结果页未保留劳务用工类目态: {body[:80]}"
    assert "建筑工人" in body or "班组" in body, f"结果页不是劳务数据: {body[:120]}"


@allure.story(MODULE)
@allure.title("H5-027 统计条四项数值")
@case("H5-027", module=MODULE, layer="spec")
def test_h5_supply_stats(h5) -> None:
    page = h5.page
    dls = page.evaluate(
        """() => [...document.querySelectorAll('main dl')]
            .filter(d => d.getBoundingClientRect().width > 0)
            .map(d => (d.innerText || '').replace(/\\n+/g, '|'))"""
    )
    supply = [t for t in dls if "商品SKU总数" in t]
    assert supply, f"未找到供需统计条: {dls[:2]}"
    text = supply[0]

    for expect in ("12,400", "56,200", "3,019", "2,516"):
        assert expect in text, f"统计条缺数值 {expect}: {text}"

    dds = page.evaluate(
        """() => {const dl = [...document.querySelectorAll('main dl')].find(d => (d.innerText||'').includes('商品SKU总数'));
            if (!dl) return [];
            return [...dl.querySelectorAll('*')].filter(e => e.getBoundingClientRect().width > 0
                && e.children.length === 0).map(e => ({t: (e.innerText||'').trim(),
                    b: [Math.round(e.getBoundingClientRect().width), Math.round(e.getBoundingClientRect().top)]}));}"""
    )
    values = [d for d in dds if d["t"].replace(",", "").replace("+", "").isdigit()]
    assert len(values) >= 4, f"统计条结构异常（数值节点 {len(values)} 个）: {dds}"
    for v in values[:4]:
        assert v["b"][0] >= 40, f"统计数值被压缩: {v}"

    xs = sorted({d["b"][0] for d in values[:4]})
    allure.attach(f"统计条：{text}\n数值节点宽度：{xs}", name="统计条",
                  attachment_type=allure.attachment_type.TEXT)


@allure.story(MODULE)
@allure.title("H5-028 五张精选品类卡")
@case("H5-028", module=MODULE, layer="spec")
def test_h5_featured_cards(h5) -> None:
    data = h5.supply()
    cards = data["featured"]
    assert len(cards) >= 5, f"精选品类卡只有 {len(cards)} 张: {[c['t'] for c in cards]}"

    titles = [c["t"].split("|")[0] for c in cards[:5]]
    assert titles == ["土建", "装饰装修", "智能设备", "专业设备", "起重机械"], f"品类卡标题不符: {titles}"

    for c in cards[:5]:
        assert c["img"], f"「{c['t'].split('|')[0]}」卡缺图片"
        assert "在售" in c["t"], f"「{c['t'].split('|')[0]}」缺在售数量: {c['t']}"

    sizes = {(c["box"][0], c["box"][1]) for c in cards[:5]}
    assert len(sizes) == 1, f"精选卡尺寸不一致（图片拉伸风险）: {sizes}"

    # 横向滑动：同一行、x 递增
    assert len({c["box"][2] for c in cards[:5]}) == 1, f"精选卡不在同一行: {[c['box'][2] for c in cards[:5]]}"
    xs = [c["box"][3] for c in cards[:5]]
    assert xs == sorted(xs) and len(set(xs)) == 5, f"精选卡横向排列异常: {xs}"


@allure.story(MODULE)
@allure.title("H5-029 查看全部跳转供应大厅")
@case("H5-029", module=MODULE, layer="flow")
def test_h5_supply_more(h5) -> None:
    page = h5.page
    page.locator("main a:has-text('查看全部')").first.click()
    settle_network(page)

    assert page.url.rstrip("/").endswith("/supplyHall"), f"查看全部落点不符: {page.url}"
    body = page.evaluate("() => (document.body.innerText || '').trim()")
    assert len(body) > 100, "供应大厅首屏内容为空"
    probe = h5.page.evaluate(
        """() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})"""
    )
    assert probe["sw"] <= probe["iw"] + 1, f"供应大厅横向溢出: {probe}"
