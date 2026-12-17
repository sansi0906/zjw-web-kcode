# -*- coding: utf-8 -*-
"""价格信息（H5，iPhone 12 390×844）组件层：只读事实，不做断言。

实测（2026-12-08）：移动端是「请前往电脑端访问」引导页，只有：
登录 / 注册 / 请前往电脑端访问 / PC 地址 / 复制链接
没有表格、没有 4 个 tab、没有分类树、没有分页、没有业务页脚。
"""
from __future__ import annotations

from support.ui import settle

from playwright.sync_api import Page

from support import registry

SITE = "price_info_h5"


class H5PRCPage:
    def __init__(self, page: Page, site: str = SITE) -> None:
        self.page = page
        self.site = site
        self.cfg = registry.site(site)

    def ready(self) -> "H5PRCPage":
        self.page.wait_for_function(
            """() => document.body && document.body.innerText.includes('请前往电脑端访问')""",
            timeout=20000)
        return self

    def url(self) -> str:
        return self.page.url

    def text(self) -> str:
        return self.page.locator("body").inner_text()

    def overflow(self) -> tuple[int, int]:
        return self.page.evaluate(
            "() => [document.documentElement.scrollWidth, document.documentElement.clientWidth]")

    def guide_tip(self) -> str:
        return self.cfg["guide"]["tip"] if self.cfg["guide"]["tip"] in self.text() else ""

    def pc_url_text(self) -> str:
        """页面上明文展示的 PC 地址（取自真实配置，不硬编码端口）"""
        for line in self.text().splitlines():
            if line.strip().startswith("http"):
                return line.strip()
        return ""

    def copy_btn(self) -> str:
        """返回「复制链接」入口文本，没有返回空串"""
        want = self.cfg["guide"]["copy_text"]
        return self.page.evaluate(
            """(want) => { const e = [...document.querySelectorAll('div,span,button,a')]
                 .find(x => x.children.length === 0 && (x.textContent||'').trim() === want &&
                   x.getBoundingClientRect().width > 0);
               return e ? e.textContent.trim() : ''; }""", want)

    def click_copy(self) -> None:
        want = self.cfg["guide"]["copy_text"]
        self.page.evaluate(
            """(want) => { const e = [...document.querySelectorAll('div,span,button,a')]
                 .find(x => (x.textContent||'').trim() === want &&
                   x.getBoundingClientRect().width > 0);
               if (e) e.click(); }""", want)
        settle(self.page)

    def rendered(self, want: str) -> bool:
        return want in self.text()
