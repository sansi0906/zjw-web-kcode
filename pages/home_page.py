# -*- coding: utf-8 -*-
"""首页页面级聚合对象。

只聚合首页的组件，不复制组件定位：所有事实仍由 pages/components/ 读取。
用例可以按需取 `home.header`、`home.banner`、`home.floors["supply"]`，
也可以继续直接实例化单个组件，避免为了“页面对象”而增加无意义的间接层。
"""
from __future__ import annotations

from typing import Literal

from playwright.sync_api import Page

from pages.base import BasePage
from pages.components.all_services import AllServices
from pages.components.floor import (
    FinanceFloor,
    Floor,
    PolicyFloor,
    PublicFloor,
    SmartFloor,
    SupplyFloor,
)
from pages.components.floor_nav import FloorNav
from pages.components.header_nav import HeaderNav
from pages.components.hero import BannerCarousel, HeroSidebar, InquiryModal, QuickActions
from pages.components.tail import FloatingRail, PartnerWall, PlatformMetrics, SiteFooter
from support import registry
from support.ui import settle


class HomePage(BasePage):
    """首页组件聚合器；页面加载仍由 `open()` / 测试 fixture 控制。"""

    route = "/"

    def __init__(self, page: Page, site: str = "home_web") -> None:
        super().__init__(page, registry.site(site), site)
        self.header = HeaderNav(page, site)
        self.banner = BannerCarousel(page, site)
        self.quick = QuickActions(page, site)
        self.inquiry = InquiryModal(page, site)
        self.sidebar = HeroSidebar(page, site)
        self.all_services = AllServices(page, site)
        self.floor_nav = FloorNav(page)
        self.floors: dict[str, Floor] = {
            "supply": SupplyFloor(page, site),
            "smart": SmartFloor(page, site),
            "public": PublicFloor(page, site),
            "finance": FinanceFloor(page, site),
            "policy": PolicyFloor(page, site),
        }
        self.platform = PlatformMetrics(page, site)
        self.partner = PartnerWall(page, site)
        self.footer = SiteFooter(page, site)
        self.floating = FloatingRail(page, site)

    def open(
        self,
        path: str | None = None,
        *,
        wait_until: Literal["commit", "domcontentloaded", "load", "networkidle"] = "domcontentloaded",
        timeout: int = 45000,
    ) -> "HomePage":
        super().open(path or self.route, wait_until=wait_until, timeout=timeout)
        self.page.wait_for_selector(".home-rail", state="visible", timeout=timeout)
        try:
            self.page.wait_for_function(
                "() => document.querySelectorAll('.home-section').length >= 6"
                " && (document.body.innerText || '').trim().length > 2400",
                timeout=10000,
            )
        except Exception:
            pass
        settle(self.page, timeout=3000)
        return self
