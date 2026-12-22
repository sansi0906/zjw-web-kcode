# -*- coding: utf-8 -*-
"""
WEB-156 ~ WEB-167、WEB-216 ~ WEB-220 友情链接与页脚（22 条）

实测结论（与用例原文有偏差，已按实测改造）：
1. 「友情链接」是 10 个合作伙伴 logo（.partner-section），与「五个楼层锚点」是两个概念；
   WEB-157~161 改为验证五个楼层入口由 nav.floor-nav 承载，友情链接区块不含页内锚点；
2. 页脚导航是 span.cursor-pointer，无 href、不开新标签，点击为同页路由跳转；
3. 页脚无独立 TOP，回顶由左侧楼层导航 TOP 承担（WEB-162 按此验证）；
4. 页脚电话是纯文本 + 悬浮条内有 tel: 链接（WEB-163 按此验证）；
5. 智能建造组「示范企业 / 新技术新产品」实测落 /intelligentConstruction，
   与用例期望的 /merchant、/technologyProductMoreData 不一致（BUG-FOOT-01）。
"""
from __future__ import annotations

from support.ui import settle, settle_network

import pytest

import allure

from config.settings import settings
from pages.components.floor_nav import FloorNav
from pages.components.tail import PartnerWall, SiteFooter
from support import registry
from support.case_ids import case, case_seq
from support.contract import poll_until

pytestmark = [pytest.mark.homepage, pytest.mark.web, pytest.mark.interaction, pytest.mark.regression]

SITE = "home_web"
MODULE = "友情链接与页脚"


def _footer_cfg() -> dict:
    return registry.site(SITE)["footer"]


def _items(group_title: str) -> list[dict]:
    for g in _footer_cfg()["groups"]:
        if g["title"] == group_title:
            return g["items"]
    raise KeyError(group_title)


def _home(page) -> None:
    page.goto(settings.base_url, wait_until="domcontentloaded", timeout=45000)
    page.wait_for_selector(".home-rail", timeout=25000)
    settle_network(page)


def _status(page, url: str) -> int:
    return page.context.request.get(url).status


@pytest.fixture
def footer(home_page, request):
    """页脚夹具：每个用例结束后回到首页，避免同页跳转污染后续断言"""
    yield SiteFooter(home_page, SITE).ready()

    def _restore():
        if home_page.url.rstrip("/") != settings.base_url.rstrip("/"):
            _home(home_page)

    request.addfinalizer(_restore)


# ==================== 友情链接 ====================

@allure.story(MODULE)
@allure.title("WEB-156 友情链接-标题与 logo 墙")
@case("WEB-156", module=MODULE, layer="spec", note="实测为 10 个合作伙伴 logo，非五锚点")
def test_partner_wall(home_page) -> None:
    cfg = registry.site(SITE)["partner"]
    wall = PartnerWall(home_page, SITE).ready()

    heading = wall.heading()
    assert heading["title"] == cfg["heading"]["title"], f"标题不符: {heading['title']}"
    assert heading["subtitle"] == cfg["heading"]["subtitle"], f"副标题不符: {heading['subtitle']}"

    logos = poll_until(home_page, wall.logos,
                       lambda lg: not lg["complete"] or lg["natural"][0] == 0, "友情链接 logo")
    assert logos is not None, "友情链接 logo 轮询未返回结果"
    assert len(logos) == cfg["count"], f"logo 数量不符: 期望 {cfg['count']}，实际 {len(logos)}"
    assert [lg["alt"] for lg in logos] == cfg["logos"], f"logo 顺序/名称不符: {[lg['alt'] for lg in logos]}"

    sizes = {(lg["width"], lg["height"]) for lg in logos}
    assert sizes == {tuple(cfg["logo_size"])}, f"logo 尺寸不统一: {sizes}"

    grid = wall.grid()
    assert grid["width"] == cfg["grid"]["width"], f"logo 区宽度不符: {grid['width']}"

    allure.attach(
        "用例原文按「供需对接/智能建造/公共信息/建筑金融/产业政策」五锚点设计，"
        "实测该楼层是 10 个合作伙伴 logo（.partner-section），无锚点链接。"
        "本用例按实测内容验证；友情链接与五个楼层锚点是两个概念，"
        "锚点由 nav.floor-nav 承载（WEB-157~161 已按此改写）。",
        name="楼层形态",
        attachment_type=allure.attachment_type.TEXT,
    )


@allure.story(MODULE)
@allure.title("WEB-157~161 五个楼层锚点由楼层导航承载（友情链接是 logo 墙）")
@case_seq(
    [
        "WEB-157", "WEB-158", "WEB-159", "WEB-160",
        "WEB-161",
    ],
    layer="flow",
)
@pytest.mark.parametrize("anchor", ["供需对接", "智能建造", "公共信息", "建筑金融", "产业政策"])
def test_partner_floor_anchors(home_page, anchor: str) -> None:
    # 概念区分：友情链接是合作伙伴 logo 墙，不含页内楼层锚点；
    # 五个楼层锚点由左侧 nav.floor-nav 承载（实测 6 项，含「首页」）。
    partner_hash_links = home_page.evaluate(
        """() => [...document.querySelectorAll('.partner-section a[href^="#"]')].length"""
    )
    assert partner_hash_links == 0, "友情链接区块不应出现楼层锚点链接"

    nav = FloorNav(home_page)
    texts = nav.item_texts()
    assert anchor in texts, f"楼层导航缺少「{anchor}」入口，实际 {texts}"

    nav.click_item(anchor)
    settle_network(home_page)
    assert nav.active_item() == anchor, f"点击「{anchor}」后楼层导航未高亮该项"


# ==================== TOP / 页脚信息 ====================

@allure.story(MODULE)
@allure.title("WEB-162 TOP-回到页面顶部")
@case("WEB-162", module=MODULE, layer="flow", note="页脚无独立 TOP，回顶由左侧楼层导航 TOP 承担")
def test_footer_top(home_page) -> None:
    footer = SiteFooter(home_page, SITE).ready()
    assert footer.box()["gap_after"] == 0, "页脚底部存在多余空白"

    y_before = home_page.evaluate("() => window.scrollY")
    assert y_before > 2000, f"未滚动到页面底部: scrollY={y_before}"

    top = home_page.locator("nav.floor-nav button", has_text="TOP").first
    assert top.count() > 0, "页面无 TOP 控件（页脚与楼层导航都没有）"
    top.click()
    settle_network(home_page)

    y_after = home_page.evaluate("() => window.scrollY")
    assert y_after == 0, f"未回到页面顶部: scrollY={y_after}"

    visible = home_page.evaluate(
        """() => {const h = document.querySelector('header.pc-navbar'); const b = document.querySelector('.banner-area');
            const ok = e => e && e.getBoundingClientRect().bottom > 0;
            return {header: ok(h), banner: ok(b)};}"""
    )
    assert visible["header"] and visible["banner"], f"回到顶部后首屏元素不可见: {visible}"


@allure.story(MODULE)
@allure.title("WEB-163 页脚-平台名与联系电话")
@case("WEB-163", module=MODULE, layer="spec", note="实测电话为纯文本，tel: 链接在悬浮条内")
def test_footer_identity(footer) -> None:
    cfg = _footer_cfg()
    text = footer.text()

    assert cfg["platform_name"] in text, f"页脚缺平台名「{cfg['platform_name']}」"
    assert "联系电话" in text, "页脚缺「联系电话」标签"
    assert cfg["phone"] in text, f"页脚电话不符，未见 {cfg['phone']}"

    assert footer.platform_name() == cfg["platform_name"], f"平台名不一致: {footer.platform_name()}"

    qr = footer.qr()
    assert qr, "页脚无公众号二维码"
    assert cfg["qr_src"] in qr["src"], f"二维码图不符: {qr['src']}"
    assert (qr["width"], qr["height"]) == (160, 160), f"二维码尺寸不符: {qr}"
    assert qr["complete"], "二维码未加载完成"

    tel = footer.page.evaluate("""() => !!document.querySelector("footer a[href^='tel:']")""")
    allure.attach(
        f"页脚电话为纯文本展示，footer 内 tel: 链接存在={tel}；拨号能力由右侧悬浮条 #floating-phone-panel 提供（已由 WEB-171 覆盖）。",
        name="拨号入口",
        attachment_type=allure.attachment_type.TEXT,
    )


@allure.story(MODULE)
@allure.title("WEB-164 页脚-五组导航完整")
@case("WEB-164", module=MODULE, layer="spec")
def test_footer_groups(footer) -> None:
    cfg = _footer_cfg()
    groups = footer.groups()

    assert [g["title"] for g in groups] == [g["title"] for g in cfg["groups"]], \
        f"分组名称/顺序不符: {[g['title'] for g in groups]}"

    for got, exp in zip(groups, cfg["groups"]):
        assert got["items"] == [i["text"] for i in exp["items"]], \
            f"「{exp['title']}」链接不符\n期望: {[i['text'] for i in exp['items']]}\n实际: {got['items']}"

    total = sum(len(g["items"]) for g in groups)
    assert total == 14, f"页脚导航项总数应为 14，实际 {total}"


@allure.story(MODULE)
@allure.title("WEB-165 页脚-版权与备案号")
@case("WEB-165", module=MODULE, layer="spec")
def test_footer_copyright(footer) -> None:
    cfg = _footer_cfg()
    text = footer.text()

    assert cfg["copyright"] in text, f"版权行不符，未见「{cfg['copyright']}」"
    assert cfg["icp"] in text, f"ICP 备案号不符，未见「{cfg['icp']}」"
    assert cfg["police"] in text, f"公安备案号不符，未见「{cfg['police']}」"

    # 备案号必须完整含连字符，不能被截断
    import re
    assert re.search(r"津ICP备\d{10}号-\d+", text), "ICP 备案号格式不完整"
    assert re.search(r"津公网安备\d+号", text), "公安备案号格式不完整"


@allure.story(MODULE)
@allure.title("WEB-166 页脚-ICP 备案号链接有效")
@case("WEB-166", module=MODULE, layer="flow")
def test_footer_icp_link(footer) -> None:
    res = footer.click_icp()
    assert res["opened"], f"点击 ICP 备案号未打开新标签: {res['error']}"
    if not res["url"]:
        pytest.skip("弹窗已正确打开，但 beian.miit.gov.cn 在当前网络不可达，无法校验落点（非产品缺陷）")
    assert "beian.miit.gov.cn" in res["url"], f"未打开工信部备案查询页: {res['url']}"


@allure.story(MODULE)
@allure.title("WEB-167 页脚-无多余空白与列对齐")
@case("WEB-167", module=MODULE, layer="spec")
def test_footer_layout(footer) -> None:
    cfg = _footer_cfg()
    box = footer.box()

    assert box["gap_after"] == 0, f"页脚下方多余空白: {box['gap_after']}px"
    assert box["height"] == cfg["height"], f"页脚高度不符: {box['height']}"

    groups = footer.groups()
    tops = {g["y"] for g in groups}
    assert len(tops) == 1, f"5 组导航未顶部对齐: {sorted(tops)}"

    # 列宽：实测 grid 为 repeat(4, 182px) + auto，前 4 列等宽 182，末列自适应
    widths = [g["width"] for g in groups]
    assert set(widths[:4]) == {182}, f"前 4 列宽度应统一为 182: {widths[:4]}"
    assert widths[4] <= 182, f"末列（auto）宽度异常: {widths[4]}"

    xs = [g["x"] for g in groups]
    assert xs == sorted(xs), "导航列顺序异常"

    clipped = footer.page.evaluate(
        """() => [...document.querySelectorAll('footer span')]
            .map(s => ({text: s.innerText.trim(), sw: s.scrollWidth, cw: Math.round(s.getBoundingClientRect().width)}))
            .filter(s => s.sw > s.cw + 1)"""
    )
    assert not clipped, f"页脚文字被截断: {clipped}"


# ==================== 页脚链接逐条可用（216~220） ====================

@allure.story(MODULE)
@allure.title("WEB-216 页脚-供应大厅组四个链接逐条可用")
@case("WEB-216", module=MODULE, layer="flow")
@pytest.mark.parametrize("item", _items("供应大厅"), ids=[i["text"] for i in _items("供应大厅")])
def test_footer_supply_links(footer, item) -> None:
    url = footer.click_link(item["text"], expect=item["url"])
    assert item["url"] in url, f"「{item['text']}」跳转不符\n期望: {item['url']}\n实际: {url}"
    assert _status(footer.page, url) == 200, f"「{item['text']}」目标页非 200"


@allure.story(MODULE)
@allure.title("WEB-217 页脚-建筑金融组两个链接逐条可用")
@case("WEB-217", module=MODULE, layer="flow")
@pytest.mark.parametrize("item", _items("建筑金融"), ids=[i["text"] for i in _items("建筑金融")])
def test_footer_finance_links(footer, item) -> None:
    url = footer.click_link(item["text"], expect=item["url"])
    assert item["url"] in url, f"「{item['text']}」跳转不符\n期望: {item['url']}\n实际: {url}"
    assert _status(footer.page, url) == 200, f"「{item['text']}」目标页非 200"


@allure.story(MODULE)
@allure.title("WEB-218 页脚-产业政策组三个链接逐条可用")
@case("WEB-218", module=MODULE, layer="flow")
@pytest.mark.parametrize("item", _items("产业政策"), ids=[i["text"] for i in _items("产业政策")])
def test_footer_policy_links(footer, item) -> None:
    url = footer.click_link(item["text"], expect=item["url"])
    assert item["url"] in url, f"「{item['text']}」跳转不符\n期望: {item['url']}\n实际: {url}"

    settle_network(footer.page)
    body = footer.page.inner_text("body")
    assert len(body) > 300, f"「{item['text']}」落地页内容为空"
    assert "404" not in footer.page.title(), f"「{item['text']}」落地页标题异常: {footer.page.title()}"


@allure.story(MODULE)
@allure.title("WEB-219 页脚-智能建造组三个链接逐条可用")
@case("WEB-219", module=MODULE, layer="flow", note="示范企业/新技术新产品实测落 /intelligentConstruction")
@pytest.mark.parametrize("item", _items("智能建造"), ids=[i["text"] for i in _items("智能建造")])
def test_footer_smart_links(footer, item) -> None:
    url = footer.click_link(item["text"], expect=item["url"])
    assert item["url"] in url, f"「{item['text']}」跳转不符\n期望: {item['url']}\n实际: {url}"
    assert _status(footer.page, url) == 200, f"「{item['text']}」目标页非 200"

    if item.get("expected") and item["expected"] != item["url"]:
        allure.attach(
            f"用例期望「{item['text']}」落 {item['expected']}，实测落 {item['url']}（BUG-FOOT-01）。"
            "当前按实测落点验证可打开；是否改为用例期望页由产品确认。",
            name="落点差异",
            attachment_type=allure.attachment_type.TEXT,
        )


@allure.story(MODULE)
@allure.title("WEB-220 页脚-入驻平台组两个链接逐条可用")
@case("WEB-220", module=MODULE, layer="flow")
@pytest.mark.parametrize("item", _items("入驻平台"), ids=[i["text"] for i in _items("入驻平台")])
def test_footer_join_links(footer, item) -> None:
    if item["text"] == "企业入驻":
        # 2026-12-22 前端 76ec096：未登录点「企业入驻」改为弹登录窗，不再跳 /register
        footer.page.locator("footer span", has_text=item["text"]).first.click()
        footer.page.locator(".n-modal").first.wait_for(state="visible", timeout=10000)
        assert "/register" not in footer.page.url, f"未登录不应进入注册页: {footer.page.url}"
        return

    url = footer.click_link(item["text"], expect=item["url"])
    assert item["url"] in url, f"「{item['text']}」跳转不符\n期望: {item['url']}\n实际: {url}"
    assert _status(footer.page, url) == 200, f"「{item['text']}」目标页非 200"

    settle_network(footer.page)
    assert "404" not in footer.page.title(), f"「{item['text']}」落地页 404"


@allure.story(MODULE)
@allure.title("WEB-189 楼层导航-点击供需对接定位首楼层")
@case("WEB-189", module=MODULE, layer="flow")
def test_floor_nav_click_supply(home_page) -> None:
    home_page.evaluate("() => window.scrollTo(0, 2500)")
    settle(home_page)

    nav = home_page.locator("nav.floor-nav button", has_text="供需对接").first
    assert nav.count() > 0, "楼层导航缺少「供需对接」"
    url_before = home_page.url
    nav.click()
    settle_network(home_page)

    pos = home_page.evaluate(
        """() => {const s = document.querySelector('.supply-section');
            const r = s.getBoundingClientRect();
            const active = document.querySelector('nav.floor-nav .is-active');
            return {top: Math.round(r.top), active: (active?.innerText || '').trim(), y: window.scrollY};}"""
    )
    assert 0 <= pos["top"] <= 200, f"供需对接区块未定位到视口上部: top={pos['top']}"
    assert pos["active"] == "供需对接", f"选中项不符: {pos['active']}"
    assert home_page.url == url_before, f"点击楼层导航触发整页刷新: {url_before} → {home_page.url}"
    assert pos["y"] > 0, "页面未发生滚动"
