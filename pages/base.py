# -*- coding: utf-8 -*-
"""页面对象与组件对象的公共基类。

设计边界：
- `BasePage` 管“页面级”能力：open、等待加载、整页截图、页面非空校验；
- `BaseComponent` 管“组件级”能力：root、box、等待根节点可见、组件截图；
- 两者只共享 page/cfg/site 与截图，不做多层继承，避免把组件当页面。

站点配置仍以 `support.registry` 为唯一来源；基类不读 YAML，也不写业务断言。
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Literal, cast

from playwright.sync_api import Locator, Page, Response

from config.settings import settings
from support.ui import settle
from support.urls import absolute_url


class PageContext:
    """页面/组件共享的上下文：page + 站点配置 + 截图。"""

    def __init__(self, page: Page, cfg: dict[str, Any] | None = None, site: str = "") -> None:
        self.page = page
        self.cfg: dict[str, Any] = cfg or {}
        self.site = site

    def screenshot(self, name: str, *, full_page: bool = False) -> str:
        """保存截图到配置的 screenshots 目录，返回绝对路径。"""
        safe = "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in name)
        path = Path(settings.screenshots_dir) / f"{safe}_{int(time.time() * 1000)}.png"
        path.parent.mkdir(parents=True, exist_ok=True)
        self.page.screenshot(path=str(path), full_page=full_page)
        return str(path.resolve())


class BasePage(PageContext):
    """页面级基类：只做页面生命周期，不承载具体业务定位。"""

    route: str = ""

    def open(
        self,
        path: str | None = None,
        *,
        wait_until: Literal["commit", "domcontentloaded", "load", "networkidle"] = "domcontentloaded",
        timeout: int = 30000,
    ) -> "BasePage":
        route = path or self.route or "/"
        self.page.goto(absolute_url(route), wait_until=wait_until, timeout=timeout)
        self.wait_for_load(timeout=timeout)
        return self

    def wait_for_load(self, timeout: int = 30000) -> "BasePage":
        try:
            self.page.wait_for_load_state("domcontentloaded", timeout=timeout)
        except Exception:
            pass
        settle(self.page, timeout=min(timeout, 5000))
        return self

    def assert_loaded(self) -> "BasePage":
        text = self.page.locator("body").inner_text(timeout=10000).strip()
        assert text, "页面已打开但正文为空（疑似白屏）"
        return self

    def is_not_found_page(self, response: Response | None = None) -> bool:
        """判断当前页是否 404/未找到；由调用方决定 skip 还是断言失败。

        优先使用导航响应状态和明确的 404 容器，文本只做兜底。
        纯文本全页扫描会把正文里出现“404/页面不存在”的资讯误判成路由不可用。
        """
        if response is not None and response.status == 404:
            return True

        markers = ("404", "page not found", "页面不存在", "页面未找到", "找不到页面")
        try:
            title = (self.page.title() or "").lower()
            if any(marker in title for marker in markers):
                return True

            not_found_box = self.page.locator(
                "[data-testid='not-found'], .not-found-page, .error-404, .page-404"
            )
            if not_found_box.count() > 0:
                return True

            full_body = self.page.locator("body").inner_text(timeout=3000).strip().lower()
            body = full_body[:1200]
        except Exception:
            return False
        return bool(body) and len(full_body) <= 1200 and any(marker in body for marker in markers)


class BaseComponent(PageContext):
    """组件级基类：组件没有独立 URL，open() 不属于这一层。"""

    @property
    def root(self) -> Locator:
        selector = self.cfg.get("selector")
        assert selector, f"{type(self).__name__} 缺少 cfg['selector']，无法定位根节点"
        return self.page.locator(str(selector)).first

    def wait_for_root(self, timeout: int = 10000) -> "BaseComponent":
        self.root.wait_for(state="visible", timeout=timeout)
        return self

    def box(self) -> dict[str, float]:
        raw = self.root.bounding_box()
        return {k: round(float(v)) for k, v in cast(dict[str, float], raw or {}).items()}

    def assert_loaded(self) -> "BaseComponent":
        assert self.root.count() > 0 and self.root.is_visible(), (
            f"{type(self).__name__} 根节点不可见"
        )
        return self
