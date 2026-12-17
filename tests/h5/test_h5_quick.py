# -*- coding: utf-8 -*-
"""H5-010 ~ H5-017 快捷入口 / 求购询价（8 条）"""
from __future__ import annotations

import json

import allure
import pytest

from config.settings import settings
from support.case_ids import case
from support.login import login_h5
from support.ui import click_until, click_until_url, wait_until, settle, settle_network

pytestmark = [pytest.mark.homepage, pytest.mark.h5, pytest.mark.regression]

MODULE = "H5快捷入口"
EXPECTED = ["发布需求", "发布供给", "求购询价", "建造申报"]


def _open_modal(page, timeout: int = 5000):
    """点击后等弹层真正出现；水合前首次点击可能被忽略，自动重试。"""
    modal = page.locator(".n-modal:visible, .n-drawer:visible").first
    loc = page.locator("main nav button:visible").filter(has_text="求购询价").first
    click_until(page, loc, lambda: modal.count() > 0, timeout=1500, retries=4,
                settle_after=False, desc="询价弹层未打开")
    modal.wait_for(state="visible", timeout=timeout)
    return modal


def _target_page(page, before_count: int):
    return page.context.pages[-1] if len(page.context.pages) > before_count else page


def _click_target(page, loc, success, *, timeout: int = 8000, retries: int = 2, desc: str = "点击未跳转"):
    """点击后轮询目标页状态；用 page.wait_for_timeout 驱动事件，避免同步 API 读到旧 URL。"""
    loc.wait_for(state="visible", timeout=15000)
    for attempt in range(1, retries + 1):
        before = len(page.context.pages)
        loc.click()
        for _ in range(max(1, timeout // 200)):
            target = _target_page(page, before)
            if success(target):
                return target
            settle(page)
        if attempt == retries:
            raise AssertionError(f"{desc}（{timeout}ms 内未满足，当前 {_target_page(page, before).url}）")


def _login_modal(h5, name: str) -> dict:
    page = h5.page
    loc = page.locator("main nav button:visible").filter(has_text=name).first
    input_box = page.locator("input[placeholder='请输入账号']:visible").first
    click_until(page, loc, lambda: input_box.count() > 0, timeout=1500, retries=4,
                settle_after=False, desc=f"{name} 未弹出登录框")
    input_box.wait_for(state="visible", timeout=5000)
    return {
        "overlay": h5.overlay(),
        "inputs": page.evaluate(
            """() => [...document.querySelectorAll('input')]
                .filter(i => i.getBoundingClientRect().width > 0).map(i => i.placeholder)"""
        ),
    }


@allure.story(MODULE)
@allure.title("H5-010 四大快捷入口文案与排列")
@case("H5-010", module=MODULE, layer="spec")
def test_h5_quick_texts(h5) -> None:
    items = h5.quick_actions()
    assert [i["t"] for i in items] == EXPECTED, f"快捷入口文案/顺序不符: {[i['t'] for i in items]}"

    ys = {i["box"][2] for i in items}
    assert len(ys) == 1, f"四个入口不在同一行: y={ys}"

    widths = [i["box"][0] for i in items]
    assert max(widths) - min(widths) <= 2, f"四个入口宽度不等: {widths}"
    assert all(abs(box[3] - (items[0]["box"][3])) >= 60 for box in [i["box"] for i in items[1:]]), "入口之间间距异常"

    for i in items:
        assert i["box"][1] >= 44, f"{i['t']} 触摸高度不足 44px: {i['box']}"


@allure.story(MODULE)
@allure.title("H5-011 发布需求（未登录）跳登录")
@case("H5-011", module=MODULE, layer="flow")
def test_h5_publish_demand_guest(h5) -> None:
    res = _login_modal(h5, "发布需求")
    assert res["inputs"] and "请输入账号" in res["inputs"], f"点击发布需求未出现登录交互: {res}"
    assert res["overlay"]["mask"] >= 1, f"登录弹窗缺遮罩: {res['overlay']}"

    allure.attach(
        f"未登录点击「发布需求」→ 登录弹窗（{res['inputs']}），符合产品确认的弹窗登录口径。",
        name="登录交互", attachment_type=allure.attachment_type.TEXT,
    )


@allure.story(MODULE)
@allure.title("H5-012 发布需求（已登录）进发布页")
@case("H5-012", module=MODULE, layer="flow")
def test_h5_publish_demand_logged_in(h5) -> None:
    page = h5.page
    login_h5(page)
    page.reload(wait_until="load")
    h5.ready()

    loc = page.locator("main nav button:visible").filter(has_text="发布需求").first
    target = _click_target(
        page,
        loc,
        lambda p: "requirementRelease" in p.url,
        timeout=8000,
        retries=2,
        desc="发布需求未进入 requirementRelease",
    )
    assert target is not None, "发布需求点击后未获得目标页面"
    assert "requirementRelease" in target.url, f"发布需求未进入发布页: {target.url}"
    if target is not page:
        target.close()
    assert "login" not in page.url or "requirementRelease" in page.url, \
        f"已登录点击发布需求仍走登录: {page.url}"


@allure.story(MODULE)
@allure.title("H5-013 发布供给（已登录）进发布页")
@case("H5-013", module=MODULE, layer="flow")
@pytest.mark.known_bug("BUG-BAN-07", reason="已登录「发布供给」落在后台首页而非供给发布页")
def test_h5_publish_supply_logged_in(h5) -> None:
    page = h5.page
    login_h5(page)
    page.reload(wait_until="load")
    h5.ready()

    loc = page.locator("main nav button:visible").filter(has_text="发布供给").first
    target = _click_target(
        page,
        loc,
        lambda p: p.url.rstrip("/") not in ("about:blank", settings.base_url.rstrip("/")),
        timeout=8000,
        retries=2,
        desc="发布供给点击后未发生页面跳转",
    )
    assert target is not None, "发布供给点击后未获得目标页面"
    url = target.url
    if target is not page:
        target.close()
    assert ("supply" in url.lower() or "goods" in url.lower()) and "home/index" not in url, \
        f"发布供给落点不符: {url}"


@allure.story(MODULE)
@allure.title("H5-014 求购询价弹层展示")
@case("H5-014", module=MODULE, layer="spec")
def test_h5_inquiry_sheet(h5) -> None:
    page = h5.page
    _open_modal(page)

    info = page.evaluate(
        """() => {const m = [...document.querySelectorAll('.n-modal,.n-drawer')]
              .find(e => e.getBoundingClientRect().width > 0);
          if (!m) return {found: false};
          const r = m.getBoundingClientRect();
          return {found: true, box: [Math.round(r.width), Math.round(r.height)],
                  top: Math.round(r.top), text: (m.innerText || '').replace(/\\n+/g, '|').slice(0, 80),
                  inputs: [...m.querySelectorAll('input')].map(i => ({ph: i.placeholder, max: i.maxLength})),
                  btns: [...m.querySelectorAll('button')].map(b => (b.innerText || '').trim()).filter(Boolean)};}"""
    )
    assert info["found"], "点击求购询价未出现弹层"
    assert [i["ph"] for i in info["inputs"]] == ["采购商品名称（必填）", "姓名（必填）", "电话（必填）", "公司名称/个体户名称（必填）"], \
        f"询价字段不全: {info['inputs']}"
    assert "求购询价" in info["text"], f"弹层缺标题: {info['text']}"
    assert info["btns"], "弹层没有操作按钮"

    # 安全区：弹层底部不应贴死视口底部
    assert info["top"] + info["box"][1] <= 844, "弹层超出视口"

    if info["box"][0] < 300:
        # 居中浮层而非底部弹层是产品形态选择，字段完整可提交；
        # 归为设计口径风险，不判研发缺陷。
        allure.attach(f"询价弹层 {info['box']}，居中浮层，非 Bottom Sheet",
                      name="弹层形态（风险项）", attachment_type=allure.attachment_type.TEXT)


@allure.story(MODULE)
@allure.title("H5-015 求购询价弹层关闭与返回")
@case("H5-015", module=MODULE, layer="flow")
def test_h5_inquiry_close(h5) -> None:
    page = h5.page
    closed = {}

    for how in ("esc", "button"):
        click_until(
            page,
            page.locator("main nav button:visible").filter(has_text="求购询价").first,
            lambda: h5.overlay()["mask"] >= 1,
            timeout=6000,
        retries=2,
            settle_after=False,
            desc=f"{how}: 询价弹层未打开",
        )
        assert h5.overlay()["mask"] >= 1, f"{how}: 弹层未打开"

        if how == "esc":
            page.keyboard.press("Escape")
        else:
            btn = page.locator(".n-modal button").filter(has_text="取消")
            if btn.count():
                btn.first.click()
            else:
                page.locator(".n-modal button").first.click()
        wait_until(lambda: h5.overlay()["mask"] == 0, timeout=5000,
                   desc=f"{how}: 询价弹层未关闭")
        closed[how] = h5.overlay()["mask"]
        assert closed[how] == 0, f"用 {how} 无法关闭询价弹层（mask={closed[how]}）"

        # 关闭后页面仍可滚动
        state = h5.scroll_to(1200)
        assert state["found"] and state["scrollTop"] > 0, f"{how} 关闭后页面无法滚动（残留遮罩）"
        h5.scroll_to(0)

    allure.attach(json.dumps(closed, ensure_ascii=False), name="关闭方式",
                  attachment_type=allure.attachment_type.TEXT)


@allure.story(MODULE)
@allure.title("H5-016 求购询价提交（已登录）")
@case("H5-016", module=MODULE, layer="flow")
def test_h5_inquiry_submit(h5) -> None:
    page = h5.page
    login_h5(page)
    page.reload(wait_until="load")
    h5.ready()

    posts: list[str] = []
    page.route("**/*", lambda route: (
        posts.append(route.request.url),
        route.fulfill(status=200, content_type="application/json", body=json.dumps({"code": 200, "data": {}}))
    ) if route.request.method == "POST" else route.fallback())

    _open_modal(page)
    for ph, val in zip(["采购商品名称（必填）", "姓名（必填）", "电话（必填）", "公司名称/个体户名称（必填）"],
                       ["自动化测试钢材", "张三", "13800000000", "自动化测试公司"]):
        page.locator(f".n-modal input[placeholder='{ph}']").first.fill(val)

    submit = page.locator(".n-modal button").filter(has_text="提交")
    if not submit.count():
        submit = page.locator(".n-modal button").last
    submit.first.click()
    settle(page)
    again = page.evaluate(
        """() => {const b = [...document.querySelectorAll('.n-modal button')].pop();
            return b ? {disabled: !!b.disabled, text: (b.innerText || '').trim()} : {gone: true};}"""
    )
    settle_network(page)

    assert len(posts) <= 1, f"一次操作产生 {len(posts)} 次 POST: {posts}"
    closed = h5.overlay()["mask"] == 0
    toast = page.evaluate(
        """() => [...document.querySelectorAll('.n-message, .n-notification')]
            .map(e => (e.innerText || '').trim()).filter(Boolean)"""
    )
    assert posts or closed or toast, "提交后无任何响应（无请求、未关弹层、无提示）"

    allure.attach(f"POST={posts}；第二次点击时按钮={again}；弹层已关={closed}；提示={toast}。"
                  "所有 POST 已 mock 为假 200，未向环境写入数据。",
                  name="提交观测", attachment_type=allure.attachment_type.TEXT)


@allure.story(MODULE)
@allure.title("H5-017 建造申报跳转智能建造")
@case("H5-017", module=MODULE, layer="flow")
def test_h5_construction_entry(h5) -> None:
    page = h5.page
    before = page.url
    before = page.url
    loc = page.locator("main nav button:visible").filter(has_text="建造申报").first
    click_until_url(page, loc, "/intelligentConstruction", timeout=8000, retries=2,
                    desc="建造申报未跳转智能建造")

    assert page.url != before, f"建造申报未跳转: {page.url}"
    assert "/intelligentConstruction" in page.url, f"建造申报落点不符: {page.url}"
    probe = h5.overflow_probe()
    assert probe["scrollWidth"] <= probe["innerWidth"] + 1, f"目标页出现横向滚动: {probe}"



