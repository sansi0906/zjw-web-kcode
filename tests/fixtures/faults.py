# -*- coding: utf-8 -*-
"""共享故障注入：空列表 / 接口 500，避免每条用例重复写 route handler。

用法：
    def test_x(faults, page):
        faults.empty_news()
        page.goto(...)

约定：
- 只拦截 XHR/fetch，静态资源走 fallback；
- `calls` 保留被拦截的 URL，便于断言"确实打到了接口"；
- 空列表 payload 按当前前端消费结构返回，不修改真实数据。
"""
from __future__ import annotations

import json

import pytest
from playwright.sync_api import Page

EMPTY_NEWS = {
    "code": 0,
    "message": "ok",
    "data": {"total": 0, "list": [], "page": 1, "limit": 6},
}
EMPTY_TENDER = {
    "code": 0,
    "message": "ok",
    "data": {"data": [], "total": 0, "per_page": 10, "current_page": 1},
}


class Faults:
    def __init__(self, page: Page) -> None:
        self.page = page
        self.calls: list[str] = []

    def _json(self, pattern: str, payload: dict, status: int = 200) -> None:
        def handler(route):
            self.calls.append(route.request.url)
            route.fulfill(
                status=status,
                content_type="application/json",
                body=json.dumps(payload, ensure_ascii=False),
            )

        self.page.route(pattern, handler)

    def empty_news(self) -> None:
        """产业政策 / 行业动态列表返回空数组。"""
        self._json("**/api/gw/news/pub/page*", EMPTY_NEWS)

    def empty_tender(self) -> None:
        """招投标列表返回空数组。"""
        self._json("**/api/gw/invitation-pitch/page*", EMPTY_TENDER)

    def fail_news(self) -> None:
        """新闻列表接口返回 500。"""
        self._json(
            "**/api/gw/news/pub/page*",
            {"code": 500, "message": "mock error", "data": None},
            status=500,
        )

    def fail_tender(self) -> None:
        """招投标列表接口返回 500。"""
        self._json(
            "**/api/gw/invitation-pitch/page*",
            {"code": 500, "message": "mock error", "data": None},
            status=500,
        )

    def fail_api(self) -> None:
        """所有 XHR/fetch 返回 500，静态资源放行。"""

        def handler(route):
            req = route.request
            if req.resource_type in ("xhr", "fetch") or "/api/" in req.url:
                self.calls.append(req.url)
                route.fulfill(
                    status=500,
                    content_type="application/json",
                    body=json.dumps({"code": 500, "msg": "mock error"}, ensure_ascii=False),
                )
            else:
                route.fallback()

        self.page.route("**/*", handler)


@pytest.fixture
def faults(page: Page) -> Faults:
    return Faults(page)
