"""数字建造工具集（PC）：页面加载、关键词搜索、空态、清除与阶段切换。"""
from __future__ import annotations

import re

import allure
import pytest
from playwright.sync_api import expect

from config.settings import settings
from support.case_ids import case

pytestmark = [pytest.mark.web, pytest.mark.interaction, pytest.mark.regression]
MODULE = "数字建造工具集"
URL = f"{settings.base_url.rstrip('/')}/aiTool"
CARDS = "li.tool-card"


@pytest.fixture()
def ai_page(page):
    page.goto(URL, wait_until="domcontentloaded")
    expect(page.get_by_role("heading", name="数字建造工具集")).to_be_visible(timeout=20000)
    expect(page.locator(CARDS).first).to_be_visible(timeout=20000)
    return page


@allure.epic("数字建造工具集")
@allure.feature("PC 页面")
@allure.title("AI-W-001 页面加载：标题、6 个阶段、工具卡片")
@case("WEB-238", module=MODULE, layer="spec")
def test_ai_tool_page_loads(ai_page):
    expect(ai_page.get_by_role("group", name="建造阶段").locator("button")).to_have_count(6)
    assert ai_page.locator(CARDS).count() > 0
    first = ai_page.locator(CARDS).first
    expect(first.locator("h3")).not_to_be_empty()
    expect(first.locator("p")).not_to_be_empty()


@allure.epic("数字建造工具集")
@allure.feature("PC 页面")
@allure.title("AI-W-002 关键词搜索命中并展示各阶段计数")
@case("WEB-239", module=MODULE, layer="flow")
def test_ai_tool_search(ai_page):
    before = ai_page.locator(CARDS).count()
    box = ai_page.get_by_placeholder(re.compile("请输入关键词"))
    box.fill("AI")
    expect(ai_page.locator(CARDS).first).to_be_visible()
    after = ai_page.locator(CARDS).count()
    assert 0 < after < before
    first_stage = ai_page.get_by_role("group", name="建造阶段").locator("button").first
    expect(first_stage).to_contain_text(re.compile(r"\d+"))


@allure.epic("数字建造工具集")
@allure.feature("PC 页面")
@allure.title("AI-W-003 无结果空态与清除筛选")
@case("WEB-240", module=MODULE, layer="flow")
def test_ai_tool_empty_and_clear(ai_page):
    box = ai_page.get_by_placeholder(re.compile("请输入关键词"))
    box.fill("不存在的工具关键词")
    expect(ai_page.get_by_role("status")).to_contain_text("没有找到匹配")
    ai_page.get_by_role("button", name="清除筛选").click()
    expect(box).to_have_value("")
    assert box.input_value() == ""
    expect(ai_page.locator(CARDS).first).to_be_visible()
    assert ai_page.locator(CARDS).count() > 0


@allure.epic("数字建造工具集")
@allure.feature("PC 页面")
@allure.title("AI-W-004 阶段切换与清除按钮")
@case("WEB-241", module=MODULE, layer="flow")
def test_ai_tool_stage_and_clear_button(ai_page):
    group = ai_page.get_by_role("group", name="建造阶段")
    survey = group.get_by_role("button", name=re.compile("^勘察设计"))
    survey.click()
    expect(survey).to_have_attribute("aria-pressed", "true")
    assert survey.get_attribute("aria-pressed") == "true"
    expect(ai_page.locator(CARDS).first).to_be_visible()

    box = ai_page.get_by_placeholder(re.compile("请输入关键词"))
    box.fill("AI")
    expect(ai_page.get_by_role("button", name="清空关键词")).to_be_visible()
    ai_page.get_by_role("button", name="清空关键词").click()
    expect(box).to_have_value("")
    assert box.input_value() == ""
    expect(ai_page.locator(CARDS).first).to_be_visible()
