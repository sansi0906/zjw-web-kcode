# -*- coding: utf-8 -*-
"""企业注册页表单分组唯一性回归。

BUG-024：PC 注册页存在两个同名“企业信息”分组（第一个含执照/名称/信用代码，
第二个含协会/行业/概况），移动端同样重复。
"""
from __future__ import annotations

from support.ui import settle_network
from support.case_ids import case

import allure
import pytest

from config.settings import settings

pytestmark = [pytest.mark.web, pytest.mark.interaction, pytest.mark.regression]

MODULE = "企业注册"


def base() -> str:
    return settings.base_url.rstrip("/")


@allure.epic("企业注册")
@allure.feature("表单结构")
@allure.title("WEB-237 企业注册页「企业信息」分组只出现一次")
@case("WEB-237", module=MODULE, layer="spec")
@pytest.mark.known_bug("BUG-024", reason="注册页存在两个同名“企业信息”分组")
def test_register_enterprise_info_group_unique(page) -> None:
    page.set_viewport_size({"width": 1440, "height": 900})
    page.goto(base() + "/register", wait_until="networkidle", timeout=60000)
    settle_network(page)
    groups = page.get_by_text("企业信息", exact=True)
    visible = [groups.nth(i) for i in range(groups.count()) if groups.nth(i).is_visible()]
    assert len(visible) == 1, f"“企业信息”分组出现 {len(visible)} 次，首个位置={visible[0].bounding_box() if visible else None}"
