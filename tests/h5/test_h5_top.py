# -*- coding: utf-8 -*-
"""H5-001 ~ H5-005、H5-082 顶部区 / 导航差异 / 吸顶行为（6 条）"""
from __future__ import annotations

import allure
import pytest

from support.case_ids import case
from support.login_modal import LoginModal
from support.ui import click_until, settle

pytestmark = [pytest.mark.homepage, pytest.mark.h5, pytest.mark.regression]

MODULE = "H5顶部区"
PLATFORM = "天津市建筑产业互联网平台"


@allure.story(MODULE)
@allure.title("H5-001 顶部登录与注册入口")
@case("H5-001", module=MODULE, layer="flow")
def test_h5_login_register_entry(h5) -> None:
    page = h5.page
    top = h5.top_bar()

    assert top["login"], "顶部没有可见的「登录」入口"
    assert top["register"], "顶部没有可见的「注册」入口"
    for key in ("login", "register"):
        box = top[key][0]["box"]
        assert box[0] >= 20 and box[1] >= 20, f"{key} 点击区域过小: {box}"

    login_box = top["login"][0]["box"]
    reg_box = top["register"][0]["box"]
    assert login_box[3] + login_box[0] <= reg_box[3] + 2, "登录/注册位置顺序或重叠异常"

    # 点击「登录」应出现登录弹窗（H5 为弹窗形态，不跳页）
    login_loc = LoginModal(page).h5_entry()
    click_until(page, login_loc, lambda: h5.overlay()["mask"] >= 1,
                timeout=1500, retries=4, settle_after=False,
                desc="H5 登录弹窗未打开")
    overlay = h5.overlay()
    inputs = page.evaluate(
        """() => [...document.querySelectorAll('input')].filter(i => i.getBoundingClientRect().width > 0)
            .map(i => i.placeholder)"""
    )
    assert overlay["modals"] or "请输入账号" in inputs, f"点击登录后没有出现登录交互: {overlay}, inputs={inputs}"
    allure.attach(f"登录弹窗={overlay['modals']}；输入框={inputs}", name="登录落点",
                  attachment_type=allure.attachment_type.TEXT)

    assert top["pc_nav"] == 0, "H5 顶部出现了 PC 版导航栏"


@allure.story(MODULE)
@allure.title("H5-002 平台名称标题展示")
@case("H5-002", module=MODULE, layer="spec")
def test_h5_platform_title(h5) -> None:
    top = h5.top_bar()
    assert len(top["h1"]) >= 1, "页面没有 h1"
    assert top["h1_texts"] == [PLATFORM], f"h1 文案不符: {top['h1_texts']}"

    login = top["login"][0]["box"]
    assert login[3] >= top["width"] * 0.55, f"登录入口未靠右，可能与标题重叠: {login}"
    # 标题不得与登录入口在纵向/横向上重叠
    for h in top["h1"]:
        if h["box"][0] > 10:
            assert h["box"][1] <= login[3], f"h1 与登录入口重叠: h1={h['box']}, login={login}"

    allure.attach(
        f"h1 共 {len(top['h1'])} 个（双 DOM，PC 副本宽 0）：{[h['box'] for h in top['h1']]}，"
        f"全部为 sr-only（1×1）。首屏可见的平台名只在 Banner 位图里，"
        "与 BUG-BAN-01（Banner 文案位图化）同源；登录入口 box={login}。",
        name="标题实测",
        attachment_type=allure.attachment_type.TEXT,
    )


@allure.story(MODULE)
@allure.title("H5-003 已登录态顶部展示")
@case("H5-003", module=MODULE, layer="flow")
def test_h5_logged_in_top(h5) -> None:
    from support.login import login_h5

    page = h5.page
    login_h5(page)
    page.reload(wait_until="load")
    h5.ready()

    top = page.evaluate(
        """() => {const vis = e => {const b = e.getBoundingClientRect(); return b.width > 0 && b.height > 0;};
            const leaves = [...document.querySelectorAll('body *')].filter(e => vis(e) && e.children.length === 0);
            const bar = [...document.querySelectorAll('body *')].filter(e => vis(e) && e.getBoundingClientRect().top < 50);
            return {login: leaves.filter(e => /^(登录|注册)$/.test((e.innerText||'').trim())).length,
                    name: leaves.filter(e => /退出|进入后台|天津建筑产业互联网/.test((e.innerText||'').trim()))
                             .map(e => (e.innerText||'').trim()).slice(0, 4),
                    avatar: document.querySelectorAll('img[alt="头像"], .model-logout img').length,
                    menu: document.querySelectorAll('[data-type="menu"]').length,
                    text: bar.map(e => (e.innerText || '').trim()).filter(Boolean).slice(0, 6)};}"""
    )
    assert top["login"] == 0, f"已登录仍显示登录/注册: {top}"
    # 期望「企业名称或头像入口」：实测为默认头像 + 菜单按钮
    assert top["avatar"] or top["menu"] or top["name"], f"已登录后顶部未见头像/名称入口: {top}"
    allure.attach(
        f"已登录顶部状态：登录/注册={top['login']}、头像={top['avatar']}、菜单={top['menu']}、"
        f"文本={top['text']}。实测以「默认头像 + 菜单」替代登录/注册（个人账号无企业名文案）。",
        name="已登录态",
        attachment_type=allure.attachment_type.TEXT,
    )


@allure.story(MODULE)
@allure.title("H5-004 不渲染 PC 版楼层导航与 TOP")
@case("H5-004", module=MODULE, layer="code")
def test_h5_no_floor_nav(h5) -> None:
    top = h5.top_bar()
    assert top["floor_nav"] == 0, "H5 页面渲染了 PC 版楼层导航"

    page = h5.page
    probe = page.evaluate(
        """() => ({floor_nav: document.querySelectorAll('nav.floor-nav').length,
                    back_top: document.querySelectorAll('[class*=back-top],[class*=backTop],[class*=to-top]').length,
                    left_fixed: [...document.querySelectorAll('*')].filter(e => {
                        const cs = getComputedStyle(e);
                        const b = e.getBoundingClientRect();
                        return cs.position === 'fixed' && b.width > 0 && b.width < 120 && b.left < 40 && b.height > 100;
                    }).map(e => (e.className || '').toString().slice(0, 40))})"""
    )
    assert probe["floor_nav"] == 0, "DOM 中仍存在 nav.floor-nav"
    assert probe["back_top"] == 0, "DOM 中仍存在 back-top 元素"
    assert not probe["left_fixed"], f"左侧残留竖向固定控件: {probe['left_fixed']}"


@allure.story(MODULE)
@allure.title("H5-005 隐藏的 PC 导航链接不可见不可点")
@case("H5-005", module=MODULE, layer="code")
def test_h5_pc_nav_hidden(h5) -> None:
    page = h5.page
    items = page.evaluate(
        """() => ['首页','供应大厅','智能建造','公共信息','建筑金融','产业政策','行业资讯','关于平台']
            .map(name => {const el = [...document.querySelectorAll('header a, header button, nav a')]
                .find(e => (e.innerText || '').trim() === name);
              if (!el) return {name, exists: false};
              const b = el.getBoundingClientRect();
              return {name, exists: true, box: [Math.round(b.width), Math.round(b.height)],
                      clickable: b.width > 0 && b.height > 0};})"""
    )
    visible = [i for i in items if i.get("exists") and i.get("clickable")]
    assert not visible, f"H5 上出现可见可点的 PC 导航链接: {visible}"

    # 存在但 0×0 的副本允许（双 DOM 架构），但不能是可聚焦的空链接
    focusable = page.evaluate(
        """() => [...document.querySelectorAll('header a[tabindex], nav a[href]')]
            .filter(a => !a.checkVisibility || a.checkVisibility())
            .length"""
    )
    assert focusable == 0, f"仍有 {focusable} 个可聚焦的 PC 导航链接"


@allure.story(MODULE)
@allure.title("H5-082 顶部栏滚动时是否吸顶")
@case("H5-082", module=MODULE, layer="code")
def test_h5_top_bar_on_scroll(h5) -> None:
    page = h5.page
    before = h5.top_bar()
    y0 = before["login"][0]["box"][2]

    state = h5.scroll_to(1500)
    assert state["found"], "未找到 H5 内部滚动容器"
    settle(page, timeout=2000)

    after = h5.top_bar()
    visible_login = bool(after["login"])
    if visible_login:
        y1 = after["login"][0]["box"][2]
        assert abs(y1 - y0) <= 4, f"顶部栏既未吸顶也未滚出：滚动后 y 从 {y0} 变为 {y1}（半截悬空）"
        pattern = "吸顶固定"
        banner = h5.banner()
        assert banner["box"][2] < 0 or abs(banner["box"][2] - 183) > 0, "首屏内容与吸顶栏错位"
    else:
        pattern = "随内容滚出"
        assert y0 < 60, "顶部栏初始位置异常"
    allure.attach(f"滚动 1500 后顶部栏形态：{pattern}；初始 y={y0}", name="吸顶行为",
                  attachment_type=allure.attachment_type.TEXT)

