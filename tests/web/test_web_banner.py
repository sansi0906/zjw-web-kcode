# -*- coding: utf-8 -*-
"""
WEB-030 ~ WEB-050 Banner 与快捷入口（含右侧登录卡、资讯栏）

迁移自 testercase/01_测试用例/智建网首页测试用例_Web+H5.xlsx「Web端测试用例」Banner与快捷入口模块。
覆盖 4 个子区：Banner 轮播（030~033）、快捷入口条与求购询价弹窗（034~043）、
右侧登录卡（044~046）、右侧资讯栏（047~050）。

需要已登录企业账号的 5 条（036/038/041/045/046）当前环境无凭据，统一 skip 并注明原因，
待提供测试账号后用 --login-* 参数补跑；其余条目全部可在未登录态验证。

需求与实现不一致的 6 处登记在 data/site/home_web.yaml 的 known_issues（BUG-BAN-01~06）。
"""
from __future__ import annotations

import time

import allure
import pytest

from config.settings import settings
from pages.components.hero import HeroSidebar, InquiryModal, QuickActions
from pages.home_page import HomePage
from support import registry
from support.case_ids import case
from support.login import login, user_profile
from support.ui import settle, wait_until

pytestmark = [pytest.mark.homepage, pytest.mark.web, pytest.mark.interaction, pytest.mark.regression]

SITE = "home_web"
MODULE = "Banner与快捷入口"


@pytest.fixture
def home(open_web):
    def _banner_images(p):
        return p.wait_for_function(
            "() => [...document.querySelectorAll('.banner-area img')]"
            ".some(i => i.complete && i.naturalWidth > 0 && i.naturalHeight > 0)",
            timeout=10000,
        )

    return open_web("", selector=".banner-area", wait=_banner_images)


@pytest.fixture
def logged_home(open_web):
    """已登录首页（平台运营账号由本地 .env 的 TEST_ACCOUNT 提供，验证码固定 000000）"""
    page = open_web("", selector=".user-card")
    login(page)
    return page


@pytest.fixture
def home_obj(home):
    return HomePage(home)


@pytest.fixture
def banner(home_obj):
    return home_obj.banner


@pytest.fixture
def quick(home_obj):
    return home_obj.quick


@pytest.fixture
def modal(home_obj):
    return home_obj.inquiry


@pytest.fixture
def side(home_obj):
    return home_obj.sidebar


def _cfg(key: str) -> dict:
    return registry.site(SITE)[key]


# ==================== Banner 展示 ====================

@allure.story(MODULE)
@allure.title("WEB-030 Banner-主标题与副标题文案")
@case("WEB-030", module=MODULE, layer="spec")
@pytest.mark.known_bug("BUG-BAN-01", reason="Banner 文案位图化，slide 内无文本节点")
def test_banner_title_text(banner) -> None:
    texts = [t for t in banner.slide_texts() if t]
    assert texts, "Banner 内没有可读的主标题/副标题文本（文案疑似烧进图片）"
    assert banner.h1_text(), "缺少 h1 主标题"
    # 主标题应为全页最大字号
    size = banner.page.evaluate(
        """() => {const h = document.querySelector('h1'); return h ? parseFloat(getComputedStyle(h).fontSize) : 0;}"""
    )
    max_size = banner.page.evaluate(
        """() => Math.max(...[...document.querySelectorAll('body *')]
            .map(e => parseFloat(getComputedStyle(e).fontSize) || 0))"""
    )
    assert size >= max_size - 0.5, f"主标题字号 {size}px 不是全页最大 {max_size}px"


@allure.story(MODULE)
@allure.title("WEB-031 Banner-图片铺满且不变形")
@case("WEB-031", module=MODULE, layer="spec")
def test_banner_image_fill(banner) -> None:
    cfg = _cfg("banner")
    img = banner.current_image()
    box = banner.box()

    assert img, "未取到当前 Banner 图片"
    assert img["fit"] == cfg["image"]["object_fit"], f"object-fit 应为 cover，实际 {img['fit']}"
    assert img["width"] == box["width"] and img["height"] == box["height"], \
        f"图片未铺满容器: 图 {img['width']}x{img['height']} vs 容器 {box['width']}x{box['height']}"
    assert img["x"] == box["x"] and img["y"] == box["y"], "图片与容器未左/上对齐，存在白边"

    nat_ratio = img["naturalWidth"] / img["naturalHeight"]
    box_ratio = box["width"] / box["height"]
    assert abs(nat_ratio - box_ratio) < 0.02, \
        f"原图比例 {nat_ratio:.3f} 与容器 {box_ratio:.3f} 差异过大，cover 会裁切"
    assert img["radius"] == cfg["image"]["border_radius"], \
        f"圆角与实测定版不一致: {img['radius']}（登记值 {cfg['image']['border_radius']}）"


@allure.story(MODULE)
@allure.title("WEB-032 Banner-自动轮播与指示器同步")
@case("WEB-032", module=MODULE, layer="code")
@pytest.mark.slow
def test_banner_autoplay_and_dots(banner) -> None:
    cfg = _cfg("banner")
    tol = cfg["autoplay_tolerance_ms"] / 1000
    interval = cfg["autoplay_ms"] / 1000

    banner.move_away()
    start_src = banner.current_image()["src"]
    changes: list[float] = []
    last = start_src
    t0 = time.time()
    while time.time() - t0 < interval * 2 + 2:
        src = banner.current_image()["src"]
        if src != last:
            changes.append(round(time.time() - t0, 2))
            last = src
        settle(banner.page)

    assert changes, f"{interval * 2 + 2:.0f}s 内未发生自动切换（轮播未运行）"
    if len(changes) >= 2:
        gap = changes[1] - changes[0]
        assert abs(gap - interval) <= tol, f"轮播间隔 {gap:.2f}s，期望 {interval}s ±{tol}s"

    # 指示器：同一时刻仅一个选中，且与当前图一一对应
    dots = banner.dot_states()
    assert len(dots) == cfg["slide_count"], f"指示器数量 {len(dots)} 与轮播张数 {cfg['slide_count']} 不一致"
    assert banner.active_dot_index() is not None, f"指示器选中态异常: {[d['bg'] for d in dots]}"

    # 图与指示器同步：切换后选中位随之移动
    idx_before = banner.active_dot_index()
    src_before = banner.current_image()["src"]
    deadline = time.time() + interval + tol + 1
    while time.time() < deadline and banner.current_image()["src"] == src_before:
        settle(banner.page)
    assert banner.current_image()["src"] != src_before, "等待一轮后图片未切换"
    assert banner.active_dot_index() != idx_before, "图片已切换但指示器未同步"


@allure.story(MODULE)
@allure.title("WEB-033 Banner-鼠标悬停暂停轮播")
@case("WEB-033", module=MODULE, layer="code")
@pytest.mark.slow
def test_banner_pause_on_hover(banner) -> None:
    cfg = _cfg("banner")
    interval = cfg["autoplay_ms"] / 1000

    banner.hover()
    hovered_src = banner.current_image()["src"]
    # 时间窗口负向断言：验证“两个轮播周期内不切换”。
    # 不能用 settle 替代（settle 只等布局稳定，不会覆盖完整时间窗），
    # 但也不该一次性睡满：轮询到 deadline，切换时能立即给出失败证据。
    deadline = time.time() + interval * 2
    changed_at = None
    while time.time() < deadline:
        if banner.current_image()["src"] != hovered_src:
            changed_at = time.time()
            break
        banner.page.wait_for_timeout(200)
    assert changed_at is None, \
        f"悬停 {interval * 2:.0f}s 期间仍在自动切换，未暂停（{changed_at and changed_at - (deadline - interval * 2):.2f}s 时切换）"

    banner.move_away()
    deadline = time.time() + interval + 2
    while time.time() < deadline and banner.current_image()["src"] == hovered_src:
        settle(banner.page)
    assert banner.current_image()["src"] != hovered_src, "移出后未恢复自动轮播"


# ==================== 快捷入口展示与跳转 ====================

@allure.story(MODULE)
@allure.title("WEB-034 四大快捷入口-文案与顺序")
@case("WEB-034", module=MODULE, layer="spec")
def test_quick_actions_texts(quick) -> None:
    cfg = _cfg("quick_actions")
    expected = [f"{i['text']}|{i['caption']}" for i in cfg["items"]]
    assert quick.texts() == expected, f"快捷入口文案/顺序不符\n期望: {expected}\n实际: {quick.texts()}"

    layout = quick.layout()
    widths = {row["width"] for row in layout}
    assert len(widths) == 1, f"4 个入口宽度不等: {widths}"
    xs = [row["x"] for row in layout]
    steps = {xs[i + 1] - xs[i] for i in range(len(xs) - 1)}
    assert len(steps) == 1, f"入口间距不均: {sorted(steps)}"

    # 分隔线：第 2 个起每项左侧 1px 竖线
    for row in layout[1:]:
        assert row["dividerWidth"] == cfg["divider"]["width"], \
            f"第 {row['i'] + 1} 项缺少分隔线（{row['dividerWidth']}）"
        assert row["dividerColor"] == cfg["divider"]["color"], \
            f"分隔线颜色异常: {row['dividerColor']}"

    bar = quick.box()
    assert abs(bar["width"] - cfg["box"]["width"]) <= 2, f"快捷入口条宽度异常: {bar['width']}"


@allure.story(MODULE)
@allure.title("WEB-035 快速发布需求-未登录弹窗登录")
@case("WEB-035", module=MODULE, layer="flow")
def test_quick_publish_demand_login_redirect(quick, home) -> None:
    base = settings.base_url.rstrip("/")
    quick.click(0)
    assert home.url.rstrip("/") == base, f"未登录应停留首页弹窗，实际跳转 {home.url}"
    assert home.evaluate(
        """() => !!document.querySelector("input[placeholder*='账号'], input[placeholder*='手机']")"""
    ), "点击「快速发布需求」后未弹出登录框"


@allure.story(MODULE)
@allure.title("WEB-036 快速发布需求-已登录进后台发布页")
@case("WEB-036", module=MODULE, layer="flow")
def test_quick_publish_demand_logged_in(logged_home) -> None:
    cfg = _cfg("login")["logged_in"]
    quick = QuickActions(logged_home, SITE)

    with logged_home.context.expect_page(timeout=10000) as new_tab:
        quick.items.nth(0).click()
    target = new_tab.value
    target.wait_for_load_state("domcontentloaded")
    wait_until(lambda: "requirementRelease" in target.url, timeout=8000,
               desc="发布需求未进入需求发布页")

    assert cfg["backend_prefix"] in target.url, f"未进入后台，当前 {target.url}"
    assert "requirementRelease" in target.url, f"未进入需求发布相关页，当前 {target.url}"
    assert target.locator("body").inner_text().strip(), "后台页面空白"
    allure.attach(target.url, name="已登录-快速发布需求落地页", attachment_type=allure.attachment_type.TEXT)
    target.close()


@allure.story(MODULE)
@allure.title("WEB-037 发布供给商品-未登录弹窗登录")
@case("WEB-037", module=MODULE, layer="flow")
def test_quick_publish_goods_login_redirect(quick, home) -> None:
    base = settings.base_url.rstrip("/")
    quick.click(1)
    assert home.url.rstrip("/") == base, f"未登录应停留首页弹窗，实际跳转 {home.url}"
    assert home.evaluate(
        """() => !!document.querySelector("input[placeholder*='账号'], input[placeholder*='手机']")"""
    ), "点击「发布供给商品」后未弹出登录框"


@allure.story(MODULE)
@allure.title("WEB-038 发布供给商品-已登录进后台发布页")
@case("WEB-038", module=MODULE, layer="flow")
@pytest.mark.known_bug("BUG-BAN-07", reason="落在后台首页，非商品发布页")
def test_quick_publish_goods_logged_in(logged_home) -> None:
    cfg = _cfg("login")["logged_in"]
    quick = QuickActions(logged_home, SITE)

    with logged_home.context.expect_page(timeout=10000) as new_tab:
        quick.items.nth(1).click()
    target = new_tab.value
    target.wait_for_load_state("domcontentloaded")
    wait_until(lambda: cfg["backend_prefix"] in target.url, timeout=8000,
               desc="发布供给未进入后台")

    assert cfg["backend_prefix"] in target.url, f"未进入后台，当前 {target.url}"
    assert not target.url.rstrip("/").endswith("#/home/index"), \
        f"落在后台首页而不是商品发布页: {target.url}"
    target.close()


@allure.story(MODULE)
@allure.title("WEB-043 智能建造申报-跳转智能建造板块")
@case("WEB-043", module=MODULE, layer="flow")
def test_quick_intelligent_construction(quick, home) -> None:
    target = quick.click_new_tab(3)
    assert target.rstrip("/").split("#")[0].endswith("/intelligentConstruction"), \
        f"未跳转智能建造专区，实际 {target!r}"


# ==================== 求购询价弹窗 ====================

@allure.story(MODULE)
@allure.title("WEB-039 求购询价-点击弹出弹窗")
@case("WEB-039", module=MODULE, layer="flow")
def test_inquiry_modal_open(quick, modal, home) -> None:
    cfg = _cfg("inquiry_modal")
    base = home.url

    quick.click(2)
    assert modal.is_open(), "点击「求购询价」未弹出弹窗"
    assert home.url == base, f"弹窗不应跳转路由，当前 {home.url}"

    info = modal.info()
    assert cfg["title"] in info["texts"], f"弹窗缺少标题「{cfg['title']}」，实际: {info['texts'][:80]}"
    for ph in cfg["fields"]:
        assert ph in info["fields"], f"缺少必填字段「{ph}」，实际: {info['fields']}"
    assert info["closeBtn"] >= 1, "弹窗缺少关闭按钮"
    assert abs(info["width"] - cfg["box"]["width"]) <= 4, f"弹窗宽度异常: {info['width']}"


@allure.story(MODULE)
@allure.title("WEB-040 求购询价弹窗-未登录提交引导登录")
@case("WEB-040", module=MODULE, layer="flow")
@pytest.mark.known_bug("BUG-BAN-05", reason="未登录提交无登录引导也无成功提示")
def test_inquiry_modal_submit_requires_login(quick, modal, home) -> None:
    quick.click(2)
    assert modal.is_open(), "弹窗未打开"
    modal.fill(["自动化测试钢材", "自动化", "13800138000", "自动化测试公司"])
    modal.submit()

    login_prompt = home.evaluate(
        """() => !!document.querySelector("input[placeholder*='账号'], input[placeholder*='手机']")"""
    )
    toast = home.evaluate(
        """() => [...document.querySelectorAll('[class*=message],[class*=notification]')]
            .map(e => (e.innerText || '').trim()).filter(Boolean).join('|')"""
    )
    assert login_prompt or toast, "未登录提交后既无登录引导，也无任何提示"
    assert home.url.rstrip("/") == settings.base_url.rstrip("/"), "未登录提交不应跳转"


@allure.story(MODULE)
@allure.title("WEB-041 求购询价弹窗-已登录可正常提交")
@case("WEB-041", module=MODULE, layer="flow", note="BUG-BAN-08 无成功 toast，列表需后台核对")
def test_inquiry_modal_submit_logged_in(logged_home, factory) -> None:
    quick = QuickActions(logged_home, SITE)
    modal = InquiryModal(logged_home, SITE)

    quick.click(2)
    assert modal.is_open(), "已登录点「求购询价」未弹出弹窗"
    modal.fill(factory.inquiry())
    modal.submit()

    assert not modal.is_open(), "已登录提交后弹窗未关闭（疑似提交失败）"
    errors = logged_home.evaluate(
        """() => [...document.querySelectorAll('[class*=error],[class*=danger]')]
            .map(e => (e.innerText || '').trim()).filter(t => t && t.length < 40)"""
    )
    assert not errors, f"提交后出现错误提示: {errors}"
    allure.attach(
        "已登录提交后弹窗关闭、无错误提示；未出现成功 toast，"
        "「我的需求」列表是否新增需进后台 /zjw-manager-web 核对（本用例不含后台断言）",
        name="BUG-BAN-08 口径说明",
        attachment_type=allure.attachment_type.TEXT,
    )
    factory.attach(allure)


@allure.story(MODULE)
@allure.title("WEB-042 求购询价弹窗-关闭方式")
@case("WEB-042", module=MODULE, layer="flow")
def test_inquiry_modal_close_ways(quick, modal, home) -> None:
    for how in ("x", "mask", "esc"):
        home.goto(settings.base_url, wait_until="domcontentloaded", timeout=40000)
        home.wait_for_selector(".quick-actions", timeout=20000)
        settle(home, timeout=3000)
        quick.click(2)
        assert modal.is_open(), f"第 {how} 种方式前置：弹窗未打开"

        modal.close_by(how)
        assert not modal.is_open(), f"{how} 方式未能关闭弹窗"

        # 关闭后页面可正常操作（无残留遮罩）
        clickable = home.evaluate(
            """() => {
                const el = document.elementFromPoint(400, 300);
                return !!el && !el.closest('[class*=modal],[class*=mask],[class*=overlay]');
            }"""
        )
        assert clickable, f"{how} 方式关闭后仍有遮罩遮挡页面"


# ==================== 右侧登录卡 ====================

@allure.story(MODULE)
@allure.title("WEB-044 右侧登录卡-未登录态展示与登录入口")
@case("WEB-044", module=MODULE, layer="flow")
def test_user_card_guest(side, home) -> None:
    cfg = _cfg("sidebar")["user_card"]
    card = side.user_card()

    assert card, "未找到右侧登录卡"
    assert cfg["avatar_default_keyword"] in (card["avatarSrc"] or ""), \
        f"未登录应展示默认头像，实际 {card['avatarSrc']}"
    assert card["avatarVisible"] and card["avatarNatural"][0] > 0, "默认头像未加载"
    assert card["name"] == cfg["name"], f"欢迎语不符: {card['name']}"
    assert card["caption"] == cfg["caption"], f"说明文案不符: {card['caption']}"
    assert card["actionText"] == cfg["login_btn"], f"按钮文案不符: {card['actionText']}"

    # 步骤 2：点击「立即登录」应弹登录框（产品确认的统一交互）
    base = home.url.rstrip("/")
    side.click_login()
    home.locator("input[placeholder*='账号'], input[placeholder*='手机']").first.wait_for(
        state="visible", timeout=5000
    )
    assert home.url.rstrip("/") == base, f"登录入口不应跳页，实际 {home.url}"
    assert home.evaluate(
        """() => !!document.querySelector("input[placeholder*='账号'], input[placeholder*='手机']")"""
    ), "点击「立即登录」后未弹出登录框"


@allure.story(MODULE)
@allure.title("WEB-045 右侧登录卡-企业登录态展示")
@case("WEB-045", module=MODULE, layer="spec", note="当前账号 type=1 非企业账号，企业 logo/名称待企业账号补测")
def test_user_card_logged_in_enterprise(logged_home) -> None:
    cfg = _cfg("login")["logged_in"]
    # 头像为异步下载，先等 naturalWidth 就绪，避免把“还没加载完”误判成破图。
    try:
        logged_home.wait_for_function(
            """() => {const img = document.querySelector('.user-card img.user-avatar');
               return !!img && img.complete && img.naturalWidth > 0;}""",
            timeout=10000,
        )
    except Exception:
        pass
    card = HeroSidebar(logged_home, SITE).user_card()
    profile = user_profile(logged_home)

    assert card, "未找到右侧登录卡"
    assert card["actionText"] in cfg["actions"], f"登录态动作异常: {card['actionText']}"
    assert not logged_home.evaluate(
        """() => (document.querySelector('.user-card') || {}).innerText.includes('立即登录')"""
    ), "已登录仍显示「立即登录」按钮"
    assert card["avatarVisible"] and card["avatarNatural"][0] > 0, "登录态头像未加载（破图）"
    assert card["name"], "登录态未展示账号名称"
    assert card["name"] in (profile.get("realName") or card["name"]), \
        f"卡片名称与账号信息不一致: 卡片={card['name']} 账号={profile.get('realName')}"

    allure.attach(
        f"账号角色: type={profile.get('type')}, orgName={profile.get('orgName')}, "
        f"头像={card['avatarSrc']}\n"
        "当前账号非企业账号：卡片展示平台默认头像 + 个人姓名 + 欢迎语 + 退出登录/进入后台；"
        "需求要求的企业 logo + 企业名称 + 「企业中心」入口需企业账号补测",
        name="WEB-045 实测口径",
        attachment_type=allure.attachment_type.TEXT,
    )


@allure.story(MODULE)
@allure.title("WEB-046 右侧登录卡-协会/运营人员头像")
@case("WEB-046", module=MODULE, layer="spec")
@pytest.mark.parametrize("role", ["operator", "association"], ids=["运营", "协会"])
def test_user_card_logged_in_association(role, request) -> None:
    page = request.getfixturevalue(f"{role}_page")
    card = page.locator(".user-card")
    avatar = card.locator("img.user-avatar").first
    avatar.wait_for(state="visible", timeout=10000)
    src = (avatar.get_attribute("src") or "").strip()
    assert "platform-avatar.svg" in src or "/api/sys/file/download?path=" in src, \
        f"{role} 账号头像地址异常：{src}"
    try:
        page.wait_for_function(
            """() => {const img = document.querySelector('.user-card img.user-avatar');
               return !!img && img.complete && img.naturalWidth > 0;}""",
            timeout=10000,
        )
    except Exception:
        pass
    assert avatar.evaluate("el => el.naturalWidth") > 0, f"{role} 账号头像未加载（破图）：{src}"
    name = (card.locator(".user-name").inner_text() or "").strip()
    assert name, f"{role} 账号登录后姓名为空"


# ==================== 右侧资讯栏 ====================

@allure.story(MODULE)
@allure.title("WEB-047 右侧资讯-三标签切换")
@case("WEB-047", module=MODULE, layer="flow", note="BUG-BAN-06 选中态无下划线")
def test_news_tabs_switch(side, home) -> None:
    cfg = _cfg("sidebar")["news"]
    base = home.url

    tabs = side.tabs()
    assert [t["text"] for t in tabs] == cfg["tab_texts"], f"标签文案/数量不符: {[t['text'] for t in tabs]}"

    seen: dict[str, str] = {}
    for text in cfg["tab_texts"]:
        side.click_tab(text)
        cur = side.tabs()
        selected = [t["text"] for t in cur if t["selected"] == "true"]
        assert selected == [text], f"点击「{text}」后选中态异常: {selected}"
        active = [t for t in cur if t["text"] == text][0]
        assert active["color"] == cfg["active_color"], f"选中标签未变蓝: {active['color']}"
        assert home.url == base, "切换标签触发了整页刷新/路由跳转"

        items = side.news_items()
        assert items, f"「{text}」标签下列表为空且无空态文案"
        seen[text] = items[0]["text"]

    assert len(set(seen.values())) == len(cfg["tab_texts"]), f"三个标签数据完全相同: {seen}"


@allure.story(MODULE)
@allure.title("WEB-048 右侧资讯-条目点击进入详情")
@case("WEB-048", module=MODULE, layer="flow")
def test_news_item_opens_detail(side, home) -> None:
    target = side.click_first_news_new_tab()
    assert "/industryNews/detail/" in target, f"未跳转资讯详情，实际 {target!r}"
    assert target.rstrip("/") != settings.base_url.rstrip("/"), "仍在首页，未进入详情"


@allure.story(MODULE)
@allure.title("WEB-049 右侧资讯-更多政策跳转")
@case("WEB-049", module=MODULE, layer="flow")
def test_news_more_link(side, home) -> None:
    link = side.more_link()
    assert link["href"] == _cfg("sidebar")["news"]["more_href"], f"更多政策 href 异常: {link['href']}"

    target = side.click_more_new_tab()
    assert "tab=policy_dynamics" in target, f"未跳转行业动态列表，实际 {target!r}"


@allure.story(MODULE)
@allure.title("WEB-050 右侧资讯-长标题截断处理")
@case("WEB-050", module=MODULE, layer="spec")
def test_news_long_title_truncate(side) -> None:
    items = side.news_items()
    assert items, "资讯列表为空，无法校验截断"

    truncated = [i for i in items if i["truncated"]]
    longest = max(items, key=lambda i: len(i["text"]))
    assert longest["text"], "取不到最长标题"

    for item in items:
        assert item["whiteSpace"] == "nowrap", f"标题未单行显示: {item['whiteSpace']}"
        assert item["overflow"] == "hidden", f"标题未裁剪溢出: {item['overflow']}"
        assert item["ellipsis"] == "ellipsis", f"标题未设置省略号: {item['ellipsis']}"
        assert item["height"] <= 40, f"标题行高异常，可能换行撑破卡片: {item['height']}"
        assert item["width"] >= 150, f"标题宽度异常，可能溢出卡片: {item['width']}"

    if truncated:
        assert longest["title"] == longest["text"], "截断条目缺少 title 全文提示"
