# -*- coding: utf-8 -*-
"""H5-044 ~ H5-049 建筑金融服务（6 条）"""
from __future__ import annotations

from support.ui import settle, settle_network

import allure
import pytest

from config.settings import settings
from support.case_ids import case, case_seq

pytestmark = [pytest.mark.homepage, pytest.mark.h5, pytest.mark.regression]

MODULE = "H5建筑金融"
ORDER = ["支付担保", "履约担保", "农民工工资支付担保", "项目融资", "票据融资", "订单融资",
         "建筑工人意外险", "雇主责任险"]
HREFS = ["/paymentGuarantee", "/finance/detail/performance", "/finance/detail/wage-guarantee",
         "/finance/detail/project-financing", "/finance/detail/bill-financing",
         "/finance/detail/order-financing", "/finance/detail/worker-accident",
         "/finance/detail/employer-liability"]


def _warm(h5) -> dict:
    """滚到楼层底部触发懒渲染，再回读楼层事实"""
    page = h5.page
    h5.scroll_to_section("建筑金融服务")
    settle(page)
    for _ in range(6):
        page.evaluate(
            """() => {const sc = [...document.querySelectorAll('div')].filter(e =>
                  /(auto|scroll)/.test(getComputedStyle(e).overflowY)
                  && e.scrollHeight > e.clientHeight + 100 && e.getBoundingClientRect().width > 300)[0];
              if (sc) sc.scrollTop += 420;}"""
        )
        settle(page)
    return h5.finance()


@allure.story(MODULE)
@allure.title("H5-044 建筑金融标题与八卡排列")
@case("H5-044", module=MODULE, layer="spec")
def test_h5_finance_cards(h5) -> None:
    data = _warm(h5)
    assert data["found"], "未找到建筑金融服务楼层"
    assert "建筑金融服务" in data["text"], f"标题缺失: {data['text'][:40]}"
    assert "创新保险和普惠金融服务" in data["text"], f"副标题缺失: {data['text'][:90]}"

    cards = data["cards"]
    assert len(cards) == 8, f"产品卡数量为 {len(cards)}（应为 8）: {[c['title'] for c in cards]}"
    assert [c["title"] for c in cards] == ORDER, f"卡片标题/顺序不符: {[c['title'] for c in cards]}"
    assert [c["href"] for c in cards] == HREFS, f"卡片跳转链接不符: {[c['href'] for c in cards]}"

    assert len({c["left"] for c in cards}) == 1, f"卡片不是单列排列: {[c['left'] for c in cards]}"
    tops = [c["top"] for c in cards]
    assert tops == sorted(tops) and len(set(tops)) == 8, f"卡片纵向顺序异常: {tops}"
    assert tops[-1] - tops[0] >= 7 * 150, f"卡片间距过密，疑似重叠: {tops}"

    assert any("进入金融专区" in a["t"] for a in data["actions"]), "缺少「进入金融专区」入口"


@allure.story(MODULE)
@allure.title("H5-045 每卡描述/标签/按钮完整")
@case("H5-045", module=MODULE, layer="spec")
def test_h5_finance_card_content(h5) -> None:
    data = _warm(h5)
    cards = data["cards"]
    assert len(cards) == 8, f"未取到 8 张卡: {len(cards)}"

    assert cards[0]["btn"].startswith("立即体验"), f"支付担保按钮文案不符: {cards[0]['btn']}"
    for c in cards[1:]:
        assert "查看详情" in c["btn"], f"「{c['title']}」按钮文案不符: {c['btn']}"

    for c in cards:
        assert c["w"] >= 320, f"「{c['title']}」卡片未占满宽度: {c['w']}"
        assert len(c["desc"]) >= 8, f"「{c['title']}」缺描述文案: {c!r}"
        assert len(c["chips"]) >= 2, f"「{c['title']}」标签少于 2 个: {c['chips']}"
        assert c["btn_bottom"] <= c["card_bottom"] + 1, \
            f"「{c['title']}」按钮溢出卡片（与标签/描述重叠）: btn={c['btn_bottom']} card={c['card_bottom']}"


@allure.story(MODULE)
@allure.title("H5-046 支付担保与履约担保跳转")
@case("H5-046", module=MODULE, layer="flow")
def test_h5_finance_payment_and_performance(h5) -> None:
    page = h5.page
    _warm(h5)
    page.locator("main a[href='/paymentGuarantee']").first.click()
    settle_network(page)
    assert "/paymentGuarantee" in page.url, f"支付担保落点不符: {page.url}"

    page.goto(settings.base_url, wait_until="load", timeout=60000)
    h5.ready()
    _warm(h5)
    page.locator("main a[href='/finance/detail/performance']").first.click()
    settle_network(page)
    assert "/finance/detail/performance" in page.url, f"履约担保落点不符: {page.url}"
    body = page.evaluate("() => (document.body.innerText || '')")
    assert len(body) > 60, "履约担保详情页内容为空"


@allure.story(MODULE)
@allure.title("H5-047 三类融资产品跳转")
@pytest.mark.parametrize("href", HREFS[3:6])
@case_seq(
    [
        "H5-047", "H5-047", "H5-047",
    ],
    layer="flow",
)
def test_h5_finance_financing(h5, href) -> None:
    page = h5.page
    _warm(h5)
    assert page.locator(f"main a[href='{href}']").count() >= 1, f"缺产品链接 {href}"
    page.locator(f"main a[href='{href}']").first.click()
    settle_network(page)
    assert href in page.url, f"{href} 跳转失败: {page.url}"


@allure.story(MODULE)
@allure.title("H5-048 两款保险产品跳转")
@pytest.mark.parametrize("href", HREFS[6:8])
@case_seq(
    [
        "H5-048", "H5-048",
    ],
    layer="flow",
)
def test_h5_finance_insurance(h5, href) -> None:
    page = h5.page
    _warm(h5)
    assert page.locator(f"main a[href='{href}']").count() >= 1, f"缺保险链接 {href}"
    page.locator(f"main a[href='{href}']").first.click()
    settle_network(page)
    assert href in page.url, f"{href} 跳转失败: {page.url}"


@allure.story(MODULE)
@allure.title("H5-049 进入金融专区")
@case("H5-049", module=MODULE, layer="flow")
def test_h5_finance_more(h5) -> None:
    page = h5.page
    _warm(h5)
    page.locator("main a:has-text('进入金融专区')").first.click()
    settle_network(page)
    assert page.url.rstrip("/").endswith("/finance"), f"落点不符: {page.url}"
    body = page.evaluate("() => (document.body.innerText || '').trim()")
    assert len(body) > 80, "金融专区首屏内容为空"
    probe = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
    assert probe["sw"] <= probe["iw"] + 1, f"金融专区横向溢出: {probe}"
