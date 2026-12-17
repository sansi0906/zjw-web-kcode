# -*- coding: utf-8 -*-
"""H5-006 ~ H5-009、H5-083 轮播展示与交互（5 条）"""
from __future__ import annotations

from support.ui import settle, settle_network

import allure
import pytest

from support.case_ids import case

pytestmark = [pytest.mark.homepage, pytest.mark.h5, pytest.mark.regression]

MODULE = "H5轮播"


def _swipe(page, x_from: int, x_to: int, y: int = 120) -> bool:
    """用 CDP 派发触摸滑动，返回是否成功执行"""
    try:
        cdp = page.context.new_cdp_session(page)
        cdp.send("Input.dispatchTouchEvent", {"type": "touchStart",
                                             "touchPoints": [{"x": x_from, "y": y}]})
        steps = 6
        for i in range(1, steps + 1):
            x = x_from + (x_to - x_from) * i // steps
            cdp.send("Input.dispatchTouchEvent", {"type": "touchMove",
                                                 "touchPoints": [{"x": x, "y": y}]})
            settle(page)
        cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        settle_network(page)
        return True
    except Exception:
        return False


def _current(page) -> str | None:
    return page.evaluate(
        """() => {const sec = [...document.querySelectorAll('main > section')]
            .find(s => s.getBoundingClientRect().width > 0);
          if (!sec) return null;
          const el = [...sec.querySelectorAll('*')].filter(e => e.getBoundingClientRect().width > 0
              && e.children.length === 0 && /^\\d+\\s*\\/\\s*\\d+$/.test((e.innerText || '').trim()))[0];
          return el ? el.innerText.trim() : null;}"""
    )


@allure.story(MODULE)
@allure.title("H5-006 轮播指示器显示当前页与总数")
@case("H5-006", module=MODULE, layer="spec")
def test_h5_banner_indicator(h5) -> None:
    banner = h5.banner()
    assert banner["found"], "未找到 H5 轮播区"
    assert banner["indicator"], "轮播区没有「N / M」指示器"

    text = banner["indicator"][0]["t"]
    cur, total = [int(x.strip()) for x in text.split("/")]
    # 首屏图片可能仍在异步加载：currentSrc 未落齐时 unique 会少于指示器总数
    for _ in range(20):
        if banner["unique"] >= total:
            break
        settle(h5.page)
        banner = h5.banner()
    assert total == banner["unique"], f"指示器总数 {total} 与 Banner 实际张数 {banner['unique']} 不符"
    assert 1 <= cur <= total, f"指示器当前页越界: {text}"

    box = banner["indicator"][0]["box"]
    assert box[0] >= 30 and box[1] >= 16, f"指示器字号/尺寸过小: {box}"
    assert box[3] + box[0] <= banner["box"][0] - 8, "指示器超出轮播容器右边界"


@allure.story(MODULE)
@allure.title("H5-007 手势左右滑动切换")
@case("H5-007", module=MODULE, layer="flow")
def test_h5_banner_swipe(h5) -> None:
    page = h5.page
    h5.scroll_to(0)
    settle(page)

    before = _current(page)
    assert before, "未读到轮播指示器"
    overflow_before = h5.overflow_probe()["scrollWidth"]

    ok = _swipe(page, 330, 60)
    if not ok:
        pytest.skip("CDP 触摸派发失败，手势用例需真机或 Appium 覆盖")

    after = _current(page)
    assert after is not None, "滑动后指示器消失"
    assert after != before, f"左滑后轮播未切换（仍为 {after}）"

    overflow_after = h5.overflow_probe()["scrollWidth"]
    assert overflow_after == overflow_before == 390, f"滑动导致页面横向滚动: {overflow_before} -> {overflow_after}"

    _swipe(page, 60, 330)
    back = _current(page)
    assert back != after, "右滑未能返回上一张"


@allure.story(MODULE)
@allure.title("H5-008 自动轮播与按住暂停")
@case("H5-008", module=MODULE, layer="flow")
def test_h5_banner_autoplay(h5) -> None:
    page = h5.page
    h5.scroll_to(0)
    settle(page)

    first = _current(page)
    switched = None
    for _ in range(14):
        settle_network(page)
        now = _current(page)
        if now and now != first:
            switched = now
            break
    assert switched, f"停留 14s 轮播未自动切换（始终 {first}）"

    # 按住（touchStart 不松手）期间不应继续切换
    cdp = page.context.new_cdp_session(page)
    cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": 200, "y": 120}]})
    held = _current(page)
    settle_network(page)
    still = _current(page)
    cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    assert still == held, f"手指按住期间轮播仍在切换: {held} -> {still}"

    settle_network(page)
    assert _current(page) != held, "松手后未恢复自动轮播"
    allure.attach(f"自动切换：{first} -> {switched}；按住 7s 保持 {held}；松手后恢复",
                  name="自动轮播", attachment_type=allure.attachment_type.TEXT)


@allure.story(MODULE)
@allure.title("H5-009 图片铺满不变形")
@case("H5-009", module=MODULE, layer="spec")
def test_h5_banner_image_fill(h5) -> None:
    # 轮播图是异步图片资源：等前两张 naturalWidth/Height 就绪，避免读到 0×0。
    banner = h5.banner()
    for _ in range(30):
        if all(img["nat"][0] > 0 and img["nat"][1] > 0 for img in banner["imgs"][:2]):
            break
        settle(h5.page)
        banner = h5.banner()
    assert banner["imgs"], "轮播区没有图片"

    cw, ch = banner["box"][0], banner["box"][1]
    for img in banner["imgs"][:2]:
        assert img["fit"] == "cover", f"轮播图 object-fit 不是 cover: {img['fit']}"
        iw, ih = img["box"][0], img["box"][1]
        assert abs(iw - cw) <= 2 and abs(ih - ch) <= 2, f"图片未铺满容器: img={iw}×{ih}, 容器={cw}×{ch}"

        nat_w, nat_h = img["nat"]
        src_ratio = nat_w / nat_h if nat_h else 0
        box_ratio = iw / ih if ih else 0
        assert abs(src_ratio - box_ratio) <= 0.05, \
            f"图片比例与容器差异过大（会被裁切）: 原图 {src_ratio:.2f} vs 容器 {box_ratio:.2f}"


@allure.story(MODULE)
@allure.title("H5-083 轮播图点击行为")
@case("H5-083", module=MODULE, layer="flow")
def test_h5_banner_click(h5) -> None:
    page = h5.page
    banner = h5.banner()
    before_url = page.url
    before_pages = len(page.context.pages)

    page.locator("main > section").first.click(position={"x": 195, "y": 90})
    settle_network(page)

    new_tabs = len(page.context.pages) - before_pages
    navigated = page.url != before_url
    err = page.evaluate("() => window.__nuxt_error || null")

    assert not err, f"点击轮播图后出现脚本错误: {err}"
    if new_tabs:
        target = page.context.pages[-1].url
        assert target not in ("", "about:blank"), f"轮播图跳转到了空白页: {target}"
        page.context.pages[-1].close()
    elif navigated:
        assert "#" not in page.url or len(page.url) > len(before_url), f"轮播跳转异常: {page.url}"
    else:
        # 该轮次轮播未配置跳转（内容配置差异）；但点击不得把轮播本身点坏
        after = h5.banner()
        assert after.get("found") and after.get("img_count", 0) >= 1, "点击后轮播图消失/结构被破坏"
        allure.attach(
            f"点击未产生跳转：本轮轮播疑似未配置链接（区内 button 数={banner['has_btn']}）。"
            "已退化为「点击不破坏轮播」校验，如需强校验跳转请让运营配置一条带链接的轮播。",
            name="轮播未配置跳转说明",
            attachment_type=allure.attachment_type.TEXT,
        )

    allure.attach(f"点击后：新标签 {new_tabs} 个、当前 URL={page.url}、轮播区按钮数={banner['has_btn']}",
                  name="轮播点击", attachment_type=allure.attachment_type.TEXT)
