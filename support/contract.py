# -*- coding: utf-8 -*-
"""列表类板块的「契约式断言」——数据每天变，断言结构不变。

首页是静态配置，可以断言"第 3 条资讯标题是 XXX"；
供应大厅、价格信息这类板块是后端数据驱动，条数和文案都会变，硬比对只会天天红。
所以这里只断言"不会因为运营换数据而失效"的契约：

- 条数：给区间（页面一屏 30 条，实际 20~30 都可能），不写精确值；
- 字段：标题非空、价格符合「数字(+小数)元/单位」、地区符合「省市区」形态；
- 集合：筛选/翻页后「列表集合必须真的变了」，只变 url 不变内容就是假筛选；
- 空态：无数据时必须有占位文案，不能白屏；
- 布局：无横向溢出、图片全部加载完成。

违反契约 = 真问题（断言红，进 BUG 清单）；
文案漂移 = 内容问题（support/content.py 记 CONTENT-DRIFT 后 xfail，不阻塞回归）。
"""
from __future__ import annotations

import re
import time

import allure

PRICE_RE = re.compile(r"^¥?\s*\d[\d,]*(?:\.\d+)?\s*元\s*/\s*\S+$")
PRICE_TEXT_RE = re.compile(r"^¥?\s*[\u4e00-\u9fa5A-Za-z0-9]{1,6}$")
DATE_MD = re.compile(r"^\d{2}-\d{2}$")
DATE_YMD = re.compile(r"^\d{4}-\d{2}-\d{2}$")
REGION_RE = re.compile(r"^[\u4e00-\u9fa5]{2,}(?:省|市|自治区)(?:[\u4e00-\u9fa5]{2,}(?:市|区|县|旗))?")


def assert_count_range(n: int, lo: int, hi: int, label: str) -> None:
    """列表条数只断言区间：数据增减不该让回归变红"""
    assert lo <= n <= hi, f"{label} 条数越界：期望 {lo}~{hi}，实际 {n}"


def assert_price(text: str, label: str) -> None:
    """价格格式：数字+「元/单位」，或需求允许的 1~6 字文字价格（面议/电联等）。"""
    value = (text or "").strip()
    assert PRICE_RE.match(value) or PRICE_TEXT_RE.match(value), (
        f"{label} 价格格式不符（应为「数字 元/单位」或 1~6 字文字价格）：{text!r}"
    )


def assert_region(text: str, label: str) -> None:
    """地区形态：天津市天津市静海区 / 山东省菏泽市曹县"""
    assert REGION_RE.match(text or ""), f"{label} 地区格式不符：{text!r}"


def assert_date(text: str, label: str) -> None:
    assert DATE_MD.match(text or "") or DATE_YMD.match(text or ""), \
        f"{label} 日期格式不符（MM-DD 或 YYYY-MM-DD）：{text!r}"


def assert_changed(before: list[str], after: list[str], label: str) -> None:
    """筛选/翻页必须让列表集合真的变化，只变 URL 是假筛选"""
    if before == after:
        allure.attach(f"变化前 {len(before)} 条：{before[:5]}\n变化后 {len(after)} 条：{after[:5]}",
                      name=f"{label}-列表未变化", attachment_type=allure.attachment_type.TEXT)
    assert before != after, f"{label}：操作后列表集合完全一致，疑似假筛选/假翻页"


def assert_empty_state(page, label: str) -> str:
    """无数据时要有占位文案，不能只留一片空白"""
    text = page.locator("body").inner_text()
    ok = any(k in text for k in ("没有找到相关数据", "暂无", "无数据", "没有更多"))
    assert ok, f"{label} 空列表缺少空态文案（应含「没有找到相关数据/暂无」）"
    return text


def assert_no_overflow(page, label: str) -> dict:
    """横向溢出：scrollWidth 不得超过视口 1px（移动端尤其常见）"""
    m = page.evaluate(
        """() => ({sw: document.documentElement.scrollWidth,
                  cw: document.documentElement.clientWidth,
                  bw: document.body.scrollWidth})"""
    )
    assert m["sw"] <= m["cw"] + 1, f"{label} 出现横向溢出：scrollWidth {m['sw']} > clientWidth {m['cw']}"
    return m


def assert_images_loaded(page, selector: str, label: str, timeout_s: float = 15.0) -> int:
    """图片必须真的下载完成（naturalWidth>0），防「灰块占位」。

    图片是异步下载的，并行执行时 CDN/应用服务器会更慢，因此轮询等待而非一次性断言。
    """
    deadline = time.monotonic() + timeout_s
    imgs: list[dict] = []
    bad: list[dict] = []
    while True:
        imgs = page.evaluate(
            """(sel) => [...document.querySelectorAll(sel)].map(i => ({
                 src: i.getAttribute('src'), nw: i.naturalWidth, ok: i.complete}))""",
            selector,
        )
        bad = [i for i in imgs if not i["ok"] or not i["nw"]]
        if imgs and not bad:
            return len(imgs)
        if time.monotonic() >= deadline:
            break
        page.wait_for_timeout(500)
    assert imgs, f"{label} 未渲染任何图片"
    assert not bad, f"{label} 有 {len(bad)} 张图 {timeout_s:.0f}s 内未加载完成: {bad[:3]}"
    return len(imgs)


def poll_until(page, getter, is_bad, label: str, timeout_s: float = 30.0, allow_empty: bool = False):
    """轮询读取页面事实，直到没有 bad 项。

    用于异步资源（图片、列表、分页）在并行执行时加载变慢的场景：
    getter 返回列表，is_bad 判定单条是否仍未就绪。
    allow_empty=True 时，列表为空视为就绪（例如宣传图可能只用 background-image）。
    """
    deadline = time.monotonic() + timeout_s
    items: list = []
    bad: list = []
    while True:
        items = getter()
        bad = [i for i in items if is_bad(i)]
        if not items and allow_empty:
            return items
        if items and not bad:
            return items
        if time.monotonic() >= deadline:
            break
        page.wait_for_timeout(500)
    assert items, f"{label} 未渲染任何内容"
    assert not bad, f"{label} 有 {len(bad)} 项 {timeout_s:.0f}s 内未就绪: {bad[:3]}"


def assert_not_blank(page, keywords: list[str], label: str) -> None:
    """白屏兜底：页面必须有正文且命中关键区块"""
    text = page.locator("body").inner_text().strip()
    assert len(text) > 50, f"{label} 页面正文过短（疑似白屏）：{text[:40]!r}"
    for kw in keywords:
        assert kw in text, f"{label} 缺少关键区块「{kw}」"
