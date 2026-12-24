# -*- coding: utf-8 -*-
"""
ASN-W-001 ~ ASN-W-022 产业协会 PC 落地页（2026-12 改版后）

真实页面事实（2026-12-16 实测）：
- 路由 /industryAssociation，h1 = 产业协会
- 6 个 section：Hero、会员特色服务、矩阵协同机制、天津市协会矩阵、津京冀辐射圈、CTA
- 会员特色服务 8 张卡；矩阵协同机制 4 项；市级专业协会 10 家、区级组织 2 家
- 津京冀可见协会 9 家，服务闭环 6 项
- 页面大量使用固定 1440px 宽度，1366/1280 视口下 section 仍为 1440，右侧被裁切（UI-06）

本文件直接按真实 DOM 断言，不再依赖旧版“泥嚎哇 / .n-card=10”页面资产。
"""
from __future__ import annotations

from support.ui import settle_network

import re

import allure
import pytest

from config.settings import settings
from support.case_ids import case
from support.contract import assert_no_overflow
from support.login import login

pytestmark = [pytest.mark.web, pytest.mark.interaction, pytest.mark.regression]

MODULE = "产业协会"
ROUTE = "/industryAssociation"

SERVICE_TITLES = [
    "独立数字主页",
    "会员档案管理",
    "培训与活动组织",
    "行业自律与信用",
    "行业数据看板",
    "供需对接撮合",
    "金融与保函通道",
    "AI工具集赋能",
]
MECHANISM_TITLES = ["市场牵引", "区级落地", "平台支撑", "数据回流"]
CITY_ASSOCIATIONS = [
    "天津市建筑业协会",
    "天津市钢结构幕墙和门窗协会",
    "天津市勘察设计协会",
    "天津市环境装饰协会",
    "天津市建材业协会",
    "天津市建设工程造价和招投标管理协会",
    "天津市建设监理协会",
    "天津市房地产估价师协会",
    "天津市混凝土行业协会",
    "天津市钢结构协会",
]
DISTRICT_ASSOCIATIONS = ["天津市滨海新区建筑业协会", "天津市东丽区建筑企业协会"]
REGION_ASSOCIATIONS = [
    "天津市建筑业协会",
    "北京市建筑业联合会",
    "北京市建筑装饰协会",
    "河北省建筑业协会",
    "河北省建筑装饰协会",
    "河北省建筑材料工业协会",
    "河北省砂石协会",
    "河北雄安新区建筑业协会",
    "石家庄市建筑协会",
]
LOOP_ITEMS = ["资质互认", "联合评优", "技术交流", "产业链协同", "人才共培", "市场共享"]


def base() -> str:
    return settings.base_url.rstrip("/")


@pytest.fixture
def asn(page):
    page.set_viewport_size({"width": 1920, "height": 1080})
    page.goto(base() + ROUTE, wait_until="domcontentloaded", timeout=45000)
    page.wait_for_selector("h1", timeout=25000)
    page.wait_for_function(
        "() => document.querySelectorAll('section').length >= 6"
        " && (document.body.innerText || '').includes('天津市协会矩阵')",
        timeout=15000,
    )
    return page


def _section(page, index: int):
    return page.locator("section").nth(index)


def _texts(locator) -> list[str]:
    return [t.strip() for t in locator.all_inner_texts() if t.strip()]


@allure.story(MODULE)
@allure.title("产业协会-落地页可达且主标题正确")
@case("ASN-W-001", module=MODULE, layer="spec")
def test_landing(asn) -> None:
    assert "天津市建筑产业互联网平台" in asn.title(), f"标题：{asn.title()}"
    assert asn.locator("h1").inner_text().strip() == "产业协会"
    assert len(asn.locator("section").all()) == 6, "页面 section 数不是 6，结构可能再次改版"


@allure.story(MODULE)
@allure.title("产业协会-顶部导航 7 个一级入口且当前项高亮")
@case("ASN-W-002", module=MODULE, layer="ui")
def test_nav(asn) -> None:
    nav = asn.locator("header a, .pc-navbar a, nav a")
    texts = _texts(nav)
    expected = ["首页", "供应大厅", "智能建造", "价格信息", "产业金融", "产业政策", "产业协会"]
    for name in expected:
        assert name in texts, f"导航缺少「{name}」：{texts}"
    active = asn.locator("a.router-link-active", has_text="产业协会")
    assert active.count() >= 1, "当前「产业协会」未高亮"


@allure.story(MODULE)
@allure.title("产业协会-Hero 主张与说明文案")
@case("ASN-W-003", module=MODULE, layer="content")
def test_hero_copy(asn) -> None:
    hero = _section(asn, 0)
    text = hero.inner_text()
    assert "聚合协会｜链接企业｜赋能产业｜共创共建" in text, f"Hero 文案：{text[:200]!r}"


@allure.story(MODULE)
@allure.title("产业协会-Hero 两个 CTA 可用且落点正确")
@case("ASN-W-004", module=MODULE, layer="interaction")
def test_hero_cta(asn) -> None:
    hero = _section(asn, 0)
    demo = hero.get_by_role("link", name="进入示范协会")
    assert demo.count() == 1, "Hero 缺少「进入示范协会」"
    assert demo.get_attribute("href") == "/industryAssociation/dongli", demo.get_attribute("href")
    assert hero.get_by_role("button", name="协会入驻").count() == 1, "Hero 缺少「协会入驻」按钮"


@allure.story(MODULE)
@allure.title("产业协会-Hero 五项平台数据完整")
@case("ASN-W-005", module=MODULE, layer="content")
def test_hero_stats(asn) -> None:
    text = _section(asn, 0).inner_text()
    expected = [
        ("天津市级+区级协会", "26"),
        ("津京冀辐射圈协会", "9"),
        ("市建协会员单位", "744"),
        ("市建协社会组织评级", "5A"),
        ("覆盖天津全部行政区", "10"),
    ]
    for label, value in expected:
        assert label in text, f"缺少指标「{label}」"
        pattern = re.escape(label) + (r"\s*5\s*A" if value == "5A" else r"\s*" + re.escape(value))
        assert re.search(pattern, text), f"指标「{label}」不是 {value}"


@allure.story(MODULE)
@allure.title("产业协会-会员特色服务 8 张卡标题与顺序")
@case("ASN-W-006", module=MODULE, layer="content")
def test_service_titles(asn) -> None:
    titles = _texts(_section(asn, 1).locator("h3"))
    assert titles == SERVICE_TITLES, f"服务卡标题：{titles}"


@allure.story(MODULE)
@allure.title("产业协会-会员特色服务每卡有实质描述")
@case("ASN-W-007", module=MODULE, layer="content")
def test_service_desc(asn) -> None:
    section = _section(asn, 1)
    for i, title in enumerate(SERVICE_TITLES):
        card_text = section.locator("h3").nth(i).locator("xpath=..").inner_text()
        assert len(card_text.replace(title, "").strip()) >= 20, f"「{title}」描述过短：{card_text!r}"


@allure.story(MODULE)
@allure.title("产业协会-会员特色服务配图全部加载")
@case("ASN-W-008", module=MODULE, layer="ui")
def test_service_images(asn) -> None:
    section = _section(asn, 1)
    section.scroll_into_view_if_needed()
    settle_network(asn)
    asn.wait_for_function(
        """() => {
            const s = document.querySelectorAll('section')[1];
            if (!s) return false;
            const imgs = [...s.querySelectorAll('img')];
            return imgs.length >= 8 && imgs.every(i => i.complete && i.naturalWidth > 0);
        }""",
        timeout=20000,
    )
    imgs = section.locator("img")
    assert len(imgs.all()) >= 8, f"服务区图片数：{len(imgs.all())}"
    broken = imgs.evaluate_all("els => els.filter(e => e.naturalWidth === 0).map(e => e.getAttribute('src'))")
    assert not broken, f"图片未加载：{broken}"


@allure.story(MODULE)
@allure.title("产业协会-矩阵协同机制 4 项标题与顺序")
@case("ASN-W-009", module=MODULE, layer="content")
def test_mechanism_titles(asn) -> None:
    titles = _texts(_section(asn, 2).locator("h3"))
    assert titles == MECHANISM_TITLES, f"机制标题：{titles}"


@allure.story(MODULE)
@allure.title("产业协会-矩阵协同机制每项有说明")
@case("ASN-W-010", module=MODULE, layer="content")
def test_mechanism_desc(asn) -> None:
    section = _section(asn, 2)
    for i, title in enumerate(MECHANISM_TITLES):
        card_text = section.locator("h3").nth(i).locator("xpath=..").inner_text()
        assert len(card_text.replace(title, "").strip()) >= 30, f"「{title}」说明过短：{card_text!r}"


@allure.story(MODULE)
@allure.title("产业协会-协会矩阵两个分类页签与默认态")
@case("ASN-W-011", module=MODULE, layer="interaction")
def test_matrix_tabs(asn) -> None:
    section = _section(asn, 3)
    for name in ("市级专业协会", "区级建筑行业组织"):
        assert section.get_by_role("button", name=name).count() == 1, f"缺少页签「{name}」"
    assert section.get_by_role("button", name="市级专业协会").get_attribute("aria-pressed") == "true"


@allure.story(MODULE)
@allure.title("产业协会-市级专业协会 10 家名单与顺序")
@case("ASN-W-012", module=MODULE, layer="content")
def test_matrix_city(asn) -> None:
    section = _section(asn, 3)
    cards = section.locator("div.grid > div, div.grid > a")
    assert cards.count() == 10, f"市级协会卡数：{cards.count()}"
    names = _texts(section.locator("div.grid p"))
    assert names == CITY_ASSOCIATIONS, f"市级协会名单：{names}"


@allure.story(MODULE)
@allure.title("产业协会-切换区级组织后 2 家名单正确")
@case("ASN-W-013", module=MODULE, layer="interaction")
def test_matrix_district(asn) -> None:
    section = _section(asn, 3)
    section.get_by_role("button", name="区级建筑行业组织").click()
    asn.wait_for_function(
        "() => (document.querySelectorAll('section')[3]?.innerText || '').includes('天津市滨海新区建筑业协会')",
        timeout=10000,
    )
    assert section.get_by_role("button", name="区级建筑行业组织").get_attribute("aria-pressed") == "true"
    cards = section.locator("div.grid > div, div.grid > a")
    assert cards.count() == 2, f"区级协会卡数：{cards.count()}"
    names = _texts(section.locator("div.grid p"))
    assert names == DISTRICT_ASSOCIATIONS, f"区级协会名单：{names}"


@allure.story(MODULE)
@allure.title("产业协会-津京冀辐射圈 9 家可见协会名单")
@case("ASN-W-014", module=MODULE, layer="content")
def test_region_names(asn) -> None:
    h3 = _texts(_section(asn, 4).locator("h3"))
    names = [x for x in h3 if x != "协会x平台服务闭环"]
    assert names[:9] == REGION_ASSOCIATIONS, f"京津冀协会名单：{names}"


@allure.story(MODULE)
@allure.title("产业协会-天津市建筑业协会简介含成立年/5A/会员数")
@case("ASN-W-015", module=MODULE, layer="content")
def test_region_tianjin(asn) -> None:
    text = _section(asn, 4).inner_text()
    for token in ("1986年成立", "国家5A级", "会员744家", "行业总产值近80%"):
        assert token in text, f"天津市建筑业协会简介缺少「{token}」"


@allure.story(MODULE)
@allure.title("产业协会-协会x平台服务闭环 6 项")
@case("ASN-W-016", module=MODULE, layer="content")
def test_loop_items(asn) -> None:
    text = _section(asn, 4).inner_text()
    for item in LOOP_ITEMS:
        assert item in text, f"服务闭环缺少「{item}」"
    assert _section(asn, 4).locator("img[src*='loop-']").count() == 6


@allure.story(MODULE)
@allure.title("产业协会-底部 CTA 标题与两个入口")
@case("ASN-W-017", module=MODULE, layer="content")
def test_bottom_cta(asn) -> None:
    section = _section(asn, 5)
    assert "加入天津市建筑产业互联网平台协会矩阵" in section.inner_text()
    assert section.get_by_role("button", name="协会入驻").count() == 1
    demo = section.get_by_role("link", name="进入示范协会")
    assert demo.count() == 1 and demo.get_attribute("href") == "/industryAssociation/dongli"


@allure.story(MODULE)
@allure.title("产业协会-页脚电话/备案号/版权完整")
@case("ASN-W-018", module=MODULE, layer="content")
def test_footer(asn) -> None:
    text = asn.locator("body").inner_text()
    for token in (
        "400-115-0629",
        "津ICP备2023000582号-12",
        "津公网安备12011002025071号",
        "2025© 工人乐（天津）科技集团股份有限公司",
    ):
        assert token in text, f"页脚缺少「{token}」"


@allure.story(MODULE)
@allure.title("产业协会-1920 宽度无横向溢出")
@case("ASN-W-019", module=MODULE, layer="ui")
def test_no_overflow_1920(asn) -> None:
    assert_no_overflow(asn, MODULE)


@allure.story(MODULE)
@allure.title("产业协会-右侧悬浮客服/意向/电话 3 个入口")
@case("ASN-W-020", module=MODULE, layer="ui")
def test_floating(asn) -> None:
    buttons = asn.locator(".pc-floating-button")
    texts = _texts(buttons)
    assert len(buttons.all()) == 3, f"悬浮按钮数：{len(buttons.all())}"
    for name in ("客服", "意向", "电话"):
        assert name in texts, f"缺少悬浮「{name}」：{texts}"


@allure.story(MODULE)
@allure.title("产业协会-1366/1280 笔记本宽度右侧内容被裁切")
@case("ASN-W-021", module=MODULE, layer="ui")
@pytest.mark.known_bug("UI-06", reason="页面 section/矩阵固定 1440px，1366/1280 视口下右侧被裁切且无横向滚动条")
def test_no_clip_notebook(asn) -> None:
    for width in (1366, 1280):
        asn.set_viewport_size({"width": width, "height": 900})
        asn.reload(wait_until="domcontentloaded")
        settle_network(asn)
        max_section = asn.evaluate(
            "() => Math.max(...[...document.querySelectorAll('section')].map(e => e.getBoundingClientRect().width))"
        )
        assert max_section <= width + 1, f"{width} 视口下 section 宽 {max_section}，右侧被裁切"


@allure.story(MODULE)
@allure.title("产业协会-非企业账号点击申请加入协会提示身份不符")
@case("ASN-W-022", module=MODULE, layer="flow")
@pytest.mark.known_bug("BUG-026", reason="已登记缺陷，详见BUG清单")
def test_join_association_non_enterprise(page) -> None:
    """需求段落 45：非企业账号误点「申请加入协会」，应弹「您的身份无法加入该协会」。"""
    page.set_viewport_size({"width": 1920, "height": 1080})
    page.goto(base(), wait_until="domcontentloaded", timeout=45000)
    login(page, account=settings.account_registered, site="home_web")
    page.goto(base() + "/industryAssociation/dongli", wait_until="domcontentloaded", timeout=45000)
    page.wait_for_selector("text=申请加入协会", timeout=25000)

    page.get_by_role("button", name=re.compile("申请加入协会")).first.click()
    modal = page.locator(".n-modal, .n-dialog, [role='dialog']")
    try:
        modal.first.wait_for(state="visible", timeout=3000)
    except Exception:  # noqa: BLE001
        pass
    text = page.locator("body").inner_text()
    assert modal.count() > 0 or "您的身份无法加入该协会" in text, (
        f"非企业账号点击「申请加入协会」后无任何提示；modal={modal.count()}，"
        f"url={page.url}"
    )
    assert "您的身份无法加入该协会" in text, f"弹窗未提示身份不符：{text[:300]!r}"
