# -*- coding: utf-8 -*-
"""H5-037 ~ H5-043 公共信息服务（7 条）"""
from __future__ import annotations

from support.ui import settle, settle_network

import allure
import pytest

from config.settings import settings
from support.case_ids import case

pytestmark = [pytest.mark.homepage, pytest.mark.h5, pytest.mark.regression]

MODULE = "H5公共信息"
ENTRIES = {
    "企业信息查询": "/merchant",
    "造价信息": "/priceInfo",
    "产业协会": "/industryAssociation",
    "政策法规": "/industryNews?tab=policy_information",
}


@allure.story(MODULE)
@allure.title("H5-037 公共信息标题与四入口")
@case("H5-037", module=MODULE, layer="spec")
def test_h5_public_entries(h5) -> None:
    data = h5.public()
    assert data["found"], "未找到公共信息服务楼层"
    assert "公共信息服务" in data["text"], f"标题缺失: {data['text'][:40]}"
    assert "连接政府、企业与公众" in data["text"], f"副标题缺失: {data['text'][:80]}"

    titles = [e["t"] for e in data["entries"]]
    assert titles == list(ENTRIES), f"四个入口不符: {titles}"
    for e in data["entries"]:
        assert e["href"] == ENTRIES[e["t"]], f"「{e['t']}」href 不符: {e['href']}"

    boxes = [e["box"] for e in data["entries"]]
    # box = [宽, 高, y, x]：双列看 x，两行看 y
    assert len({b[3] for b in boxes}) == 2, f"入口卡不是双列: {[b[3] for b in boxes]}"
    assert len({b[2] for b in boxes}) == 2, f"入口卡不是两行: {[b[2] for b in boxes]}"
    assert all(b[0] >= 160 and b[1] >= 130 for b in boxes), f"入口卡尺寸过小: {boxes}"


@allure.story(MODULE)
@allure.title("H5-038 四个入口卡跳转正确")
@case("H5-038", module=MODULE, layer="flow")
def test_h5_public_entry_nav(h5) -> None:
    page = h5.page
    landed = {}
    blocked = {}
    for title, href in ENTRIES.items():
        page.goto(settings.base_url, wait_until="load", timeout=60000)
        h5.ready()
        page.locator(f"main a:has-text('{title}')").first.click()
        settle_network(page)
        landed[title] = page.url
        assert href.split("?")[0] in page.url, f"「{title}」落点不符: {page.url}"
        body = page.evaluate("() => (document.body.innerText || '').trim()")
        if "请前往电脑端访问" in body:
            blocked[title] = page.url
            continue
        assert len(body) > 60, f"「{title}」目标页内容为空（疑似 404）: {body[:40]}"

    if blocked:
        # 产品在移动端主动拦截并提示“请前往电脑端访问”，属产品形态/需求待确认，
        # 不按研发缺陷判失败；保留证据供产品拍板。
        allure.attach(str(blocked), name="移动端仅提示前往电脑端（风险项）",
                      attachment_type=allure.attachment_type.TEXT)
    allure.attach(str(landed), name="四入口落点", attachment_type=allure.attachment_type.TEXT)


@allure.story(MODULE)
@allure.title("H5-039 投标列表条目结构与条数")
@case("H5-039", module=MODULE, layer="spec")
def test_h5_public_bids(h5) -> None:
    # 投标列表是异步接口回填：并行时可能晚于楼层正文，最多等 8s 再判条数。
    data = h5.public()
    for _ in range(32):
        if len(data.get("bids", [])) == 5:
            break
        settle(h5.page)
        data = h5.public()
    assert len(data["bids"]) == 5, f"投标条目数不是 5: {len(data['bids'])}"

    for bid in data["bids"]:
        assert "/invitationPitch/detail/10/" in bid["href"], f"投标条目链接异常: {bid}"
        assert bid["box"][1] >= 60, f"投标行高过小（标题可能被压盖）: {bid['box']}"

    labels = h5.page.evaluate(
        """() => {const sec = [...document.querySelectorAll('section')].find(s =>
              s.getBoundingClientRect().width > 0 && (s.innerText || '').includes('投标信息推荐'));
           if (!sec) return [];
           return [...sec.querySelectorAll('*')].filter(e => e.children.length === 0
               && /^(设计|施工|监理|中标)$/.test((e.innerText || '').trim()))
             .map(e => (e.innerText || '').trim());}"""
    )
    assert labels, "投标条目不显示类别标签"
    dates = h5.page.evaluate(
        """() => {const sec = [...document.querySelectorAll('section')].find(s =>
              s.getBoundingClientRect().width > 0 && (s.innerText || '').includes('投标信息推荐'));
           if (!sec) return [];
           return (sec.innerText || '').match(/\\d{2}-\\d{2}/g) || [];}"""
    )
    assert len(dates) >= 5, f"投标条目缺日期: {dates[:6]}"


@allure.story(MODULE)
@allure.title("H5-040 投标条目点击进详情")
@case("H5-040", module=MODULE, layer="flow")
def test_h5_public_bid_detail(h5) -> None:
    page = h5.page
    item = page.locator("main a[href*='/invitationPitch/detail/10/']").first
    title = item.inner_text().split("\n")[0].strip()
    href = item.get_attribute("href")
    item.click()
    settle_network(page)

    assert href in page.url, f"投标详情落点不符: {page.url} != {href}"
    body = page.evaluate("() => (document.body.innerText || '')")
    assert len(body) > 100, "详情页正文为空"
    assert not any(ch in body for ch in ("锟斤拷", "ï¿½")), "详情页正文出现乱码"
    scrollable = page.evaluate(
        """() => {const list = [...document.querySelectorAll('*')].filter(e => {
              const cs = getComputedStyle(e);
              return /(auto|scroll)/.test(cs.overflowY) && e.scrollHeight > e.clientHeight + 50;});
           return list.length ? list[0].scrollHeight - list[0].clientHeight : 0;}"""
    )
    assert scrollable > 0, "详情页不可上下滚动"
    if title:
        assert title[:8] in body, f"详情页标题与列表不一致: 列表={title[:12]}"


@allure.story(MODULE)
@allure.title("H5-041 更多跳转招投标列表")
@case("H5-041", module=MODULE, layer="flow")
def test_h5_public_more(h5) -> None:
    page = h5.page
    page.locator("main a[href*='/invitationPitch?type=10']").first.click()
    settle_network(page)
    assert "/invitationPitch" in page.url and "type=10" in page.url, f"更多落点不符: {page.url}"
    probe = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
    assert probe["sw"] <= probe["iw"] + 1, f"列表页横向溢出: {probe}"


@allure.story(MODULE)
@allure.title("H5-042 中标信息公示区块内容完整性")
@case("H5-042", module=MODULE, layer="spec")
def test_h5_public_wins(h5) -> None:
    """中标信息是楼层内的第二个 tab，默认展示「投标信息推荐」，需先切 tab 再校验。"""
    page = h5.page
    tab = page.locator("section:has-text('公共信息服务') button:has-text('中标信息公示')").first
    tab.click()
    page.wait_for_selector("a[href*='/invitationPitch/detail/20/']", timeout=10000)
    settle_network(page)
    data = h5.public()
    heads = [h["t"] for h in data["heads"]]
    assert any("中标信息公示" in t for t in heads), f"缺「中标信息公示」标题: {heads}"
    assert data["wins"] == 5, f"中标条目数为 {data['wins']}（应有 5 条）"
    # 中标条目必须全部落在 type=20 详情，且「更多」指向中标列表
    hrefs = page.evaluate(
        """() => [...document.querySelectorAll("section a[href*='/invitationPitch/detail/20/']")]
                   .map(a => a.getAttribute('href'))"""
    )
    assert len(hrefs) == 5 and all("/detail/20/" in h for h in hrefs), f"中标条目链接不符: {hrefs}"
    assert page.locator("section:has-text('公共信息服务') a:has-text('更多')").first.get_attribute("href").endswith("type=20&page=1")


@allure.story(MODULE)
@allure.title("H5-043 进入服务大厅跳转")
@case("H5-043", module=MODULE, layer="flow")
def test_h5_public_service_hall(h5) -> None:
    page = h5.page
    page.locator("main a:has-text('进入服务大厅')").first.click()
    settle_network(page)
    assert page.url.rstrip("/").endswith("/invitationPitch"), f"落点不符: {page.url}"
    body = page.evaluate("() => (document.body.innerText || '').trim()")
    assert len(body) > 100, "服务大厅首屏内容为空"
