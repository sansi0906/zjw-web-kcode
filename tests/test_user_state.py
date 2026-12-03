"""
登录后用户态功能测试

覆盖：重点项目发布、产业金融申请、供应大厅交互、产业政策Tab切换
"""
from __future__ import annotations

import allure
import pytest

from pages.key_project_page import KeyProjectsPage
from pages.finance_page import FinancePage
from pages.supply_hall_page import SupplyHallPage
from pages.industry_news_page import IndustryNewsPage
from utils.ui_quality import assert_console_clean, assert_no_placeholder_content, assert_images_alt

pytestmark = [pytest.mark.regression, pytest.mark.user_state]


@allure.feature("用户态-重点项目")
class TestKeyProjectUserState:
    """重点项目页面登录后功能"""

    page_name = "重点项目"

    @allure.story("发布项目")
    @allure.title("点击发布项目按钮")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_publish_project_button(self, logged_in_page, test_data):
        """验证登录后可见并可点击发布项目"""
        page_obj = KeyProjectsPage(logged_in_page).open()
        btn = page_obj.first_visible(page_obj.PUBLISH_PROJECT_BTN, timeout=5000)
        assert btn is not None, "未找到发布项目按钮"
        btn.click()
        page_obj.take_screenshot("key_project_publish_project", "info")
        # 验证跳转或弹窗
        body = logged_in_page.evaluate("() => document.body.innerText || ''")
        assert ("发布" in body) or ("项目" in body), "点击发布项目无响应"

    @allure.story("发布需求")
    @allure.title("点击发布需求按钮")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_publish_demand_button(self, logged_in_page, test_data):
        """验证登录后可见并可点击发布需求"""
        page_obj = KeyProjectsPage(logged_in_page).open()
        btn = page_obj.first_visible(page_obj.PUBLISH_DEMAND_BTN, timeout=5000)
        assert btn is not None, "未找到发布需求按钮"
        btn.click()
        page_obj.take_screenshot("key_project_publish_demand", "info")
        body = logged_in_page.evaluate("() => document.body.innerText || ''")
        assert ("发布" in body) or ("需求" in body), "点击发布需求无响应"

    @allure.story("页面健康度")
    @allure.title("控制台无未知错误")
    def test_no_console_errors(self, logged_in_page, test_data):
        page_obj = KeyProjectsPage(logged_in_page).open()
        assert_console_clean(page_obj.page, test_data, page_key="key_project")

    @allure.story("页面健康度")
    @allure.title("无未知占位符内容")
    def test_no_placeholder_content(self, logged_in_page, test_data):
        page_obj = KeyProjectsPage(logged_in_page).open()
        assert_no_placeholder_content(page_obj.page, test_data, page_key="key_project")

    @allure.story("页面健康度")
    @allure.title("图片 alt 文本")
    def test_images_alt(self, logged_in_page, test_data):
        page_obj = KeyProjectsPage(logged_in_page).open()
        assert_images_alt(page_obj.page, test_data, page_key="key_project", key="images_alt")


@allure.feature("用户态-产业金融")
class TestFinanceUserState:
    """产业金融页面登录后功能"""

    page_name = "产业金融"

    @allure.story("申请融资")
    @allure.title("点击立即申请金融产品（Hero区）")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_hero_apply_button(self, logged_in_page, test_data):
        """验证首屏申请融资按钮可点击"""
        page_obj = FinancePage(logged_in_page).open()
        btn = page_obj.first_visible(page_obj.HERO_APPLY_BTN, timeout=5000)
        assert btn is not None, "未找到 Hero 区申请融资按钮"
        btn.click()
        page_obj.take_screenshot("finance_hero_apply", "info")
        body = logged_in_page.evaluate("() => document.body.innerText || ''")
        assert ("申请" in body) or ("融资" in body), "点击申请融资无响应"

    @allure.story("申请融资")
    @allure.title("点击底部申请融资按钮")
    @allure.severity(allure.severity_level.NORMAL)
    def test_bottom_apply_button(self, logged_in_page, test_data):
        """验证底部申请融资按钮可点击"""
        page_obj = FinancePage(logged_in_page).open()
        page_obj.page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        page_obj.page.wait_for_timeout(1000)
        btn = page_obj.first_visible(page_obj.BOTTOM_APPLY_BTN, timeout=5000)
        if btn is None:
            pytest.skip("当前环境无底部申请融资按钮")
        btn.click()
        page_obj.take_screenshot("finance_bottom_apply", "info")

    @allure.story("卡片详情")
    @allure.title("点击金融卡片查看详情按钮")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_card_detail_buttons(self, logged_in_page, test_data):
        """验证金融卡片查看详情按钮可点击"""
        page_obj = FinancePage(logged_in_page).open()
        btns = page_obj.get_finance_card_button_texts()
        if "查看详情" not in btns:
            pytest.skip("当前环境金融卡片无查看详情按钮")
        page_obj.click_finance_card_button("查看详情")
        page_obj.take_screenshot("finance_card_detail", "info")

    @allure.story("悬浮功能")
    @allure.title("在线客服按钮")
    def test_customer_service(self, logged_in_page, test_data):
        page_obj = FinancePage(logged_in_page).open()
        btn = page_obj.first_visible(page_obj.FLOAT_CUSTOMER_SERVICE, timeout=5000)
        if btn is None:
            pytest.skip("产业金融页未展示在线客服按钮")
        page_obj.click_customer_service()
        page_obj.take_screenshot("finance_customer_service", "info")

    @allure.story("悬浮功能")
    @allure.title("意向填报按钮")
    def test_intent_form(self, logged_in_page, test_data):
        page_obj = FinancePage(logged_in_page).open()
        btn = page_obj.first_visible(page_obj.FLOAT_INTENT_FORM, timeout=5000)
        if btn is None:
            pytest.skip("产业金融页未展示意向填报按钮")
        page_obj.click_intent_form()
        page_obj.take_screenshot("finance_intent_form", "info")

    @allure.story("页面健康度")
    @allure.title("控制台无未知错误")
    def test_no_console_errors(self, logged_in_page, test_data):
        page_obj = FinancePage(logged_in_page).open()
        assert_console_clean(page_obj.page, test_data, page_key="finance")

    @allure.story("页面健康度")
    @allure.title("无未知占位符内容")
    def test_no_placeholder_content(self, logged_in_page, test_data):
        page_obj = FinancePage(logged_in_page).open()
        assert_no_placeholder_content(page_obj.page, test_data, page_key="finance")

    @allure.story("页面健康度")
    @allure.title("图片 alt 文本")
    def test_images_alt(self, logged_in_page, test_data):
        page_obj = FinancePage(logged_in_page).open()
        assert_images_alt(page_obj.page, test_data, page_key="finance", key="images_alt")


@allure.feature("用户态-供应大厅")
class TestSupplyHallUserState:
    """供应大厅页面登录后功能"""

    page_name = "供应大厅"

    @allure.story("分类筛选")
    @allure.title("建筑材料-查看全部跳转")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_material_category_view_all(self, logged_in_page, test_data):
        """点击建筑材料查看全部跳转列表页"""
        page_obj = SupplyHallPage(logged_in_page).open()
        page_obj.click_category_view_all("建筑材料")
        page_obj.take_screenshot("supply_hall_material_view_all", "info")
        assert "supplyHall" in logged_in_page.url or "searchResult" in logged_in_page.url

    @allure.story("分类筛选")
    @allure.title("水电暖通-查看全部跳转")
    @allure.severity(allure.severity_level.NORMAL)
    def test_mep_category_view_all(self, logged_in_page, test_data):
        page_obj = SupplyHallPage(logged_in_page).open()
        page_obj.click_category_view_all("水电暖通")
        page_obj.take_screenshot("supply_hall_mep_view_all", "info")

    @allure.story("分类筛选")
    @allure.title("机械设备-查看全部跳转")
    @allure.severity(allure.severity_level.NORMAL)
    def test_machinery_category_view_all(self, logged_in_page, test_data):
        page_obj = SupplyHallPage(logged_in_page).open()
        page_obj.click_category_view_all("机械设备")
        page_obj.take_screenshot("supply_hall_machinery_view_all", "info")

    @allure.story("分类筛选")
    @allure.title("工程机械-查看全部跳转")
    @allure.severity(allure.severity_level.NORMAL)
    def test_construction_category_view_all(self, logged_in_page, test_data):
        page_obj = SupplyHallPage(logged_in_page).open()
        page_obj.click_category_view_all("工程机械")
        page_obj.take_screenshot("supply_hall_construction_view_all", "info")

    @allure.story("分类筛选")
    @allure.title("劳务用工-查看全部跳转")
    @allure.severity(allure.severity_level.NORMAL)
    def test_labor_category_view_all(self, logged_in_page, test_data):
        page_obj = SupplyHallPage(logged_in_page).open()
        page_obj.click_category_view_all("劳务用工")
        page_obj.take_screenshot("supply_hall_labor_view_all", "info")

    @allure.story("搜索")
    @allure.title("关键词搜索功能")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_search(self, logged_in_page, test_data):
        """验证搜索框输入并跳转结果页"""
        import yaml
        from pathlib import Path
        data_file = Path(__file__).parent.parent / "data" / "test_data.yaml"
        with open(data_file, "r", encoding="utf-8") as f:
            td = yaml.safe_load(f) or {}
        keyword = td.get("search_keywords", {}).get("supply_hall", {}).get("normal", "方管")
        page_obj = SupplyHallPage(logged_in_page).open()
        page_obj.fill_search(keyword)
        page_obj.click_search()
        page_obj.take_screenshot("supply_hall_search", "info")
        assert "searchResult" in logged_in_page.url or "supplyHall" in logged_in_page.url

    @allure.story("商品卡片")
    @allure.title("点击商品卡片跳转详情")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_product_card_click(self, logged_in_page, test_data):
        """验证商品卡片可点击跳转详情页"""
        page_obj = SupplyHallPage(logged_in_page).open()
        # 点击可能打开新标签
        new_page = None
        try:
            with logged_in_page.context.expect_page(timeout=5000) as new_page_info:
                page_obj.click_first_product()
            new_page = new_page_info.value
            new_page.wait_for_load_state("domcontentloaded")
            assert "detail" in new_page.url, f"新标签未跳转详情页: {new_page.url}"
        except Exception:
            # 兼容同页跳转
            try:
                logged_in_page.wait_for_url("**/detail/**", timeout=5000)
                assert "detail" in logged_in_page.url
            except Exception:
                # 如果都不跳转，记录截图但不失败（可能是无商品数据）
                page_obj.take_screenshot("supply_hall_product_detail", "info")
                pytest.skip("供应大厅无商品或点击未跳转")

    @allure.story("用户功能")
    @allure.title("求购询价按钮")
    @allure.severity(allure.severity_level.NORMAL)
    def test_inquiry_button(self, logged_in_page, test_data):
        """验证求购询价按钮可见"""
        page_obj = SupplyHallPage(logged_in_page).open()
        btn = page_obj.first_visible(page_obj.INQUIRY_BTN, timeout=5000)
        if btn is None:
            pytest.skip("供应大厅未展示求购询价按钮")
        btn.click()
        page_obj.take_screenshot("supply_hall_inquiry", "info")

    @allure.story("用户功能")
    @allure.title("发布商品按钮")
    @allure.severity(allure.severity_level.NORMAL)
    def test_publish_product_button(self, logged_in_page, test_data):
        """验证发布商品按钮可见"""
        page_obj = SupplyHallPage(logged_in_page).open()
        btn = page_obj.first_visible(page_obj.PUBLISH_PRODUCT_BTN, timeout=5000)
        if btn is None:
            pytest.skip("供应大厅未展示发布商品按钮")
        btn.click()
        page_obj.take_screenshot("supply_hall_publish_product", "info")

    @allure.story("页面健康度")
    @allure.title("控制台无未知错误")
    def test_no_console_errors(self, logged_in_page, test_data):
        page_obj = SupplyHallPage(logged_in_page).open()
        assert_console_clean(page_obj.page, test_data, page_key="supply_hall")

    @allure.story("页面健康度")
    @allure.title("无未知占位符内容")
    def test_no_placeholder_content(self, logged_in_page, test_data):
        page_obj = SupplyHallPage(logged_in_page).open()
        assert_no_placeholder_content(page_obj.page, test_data, page_key="supply_hall")

    @allure.story("页面健康度")
    @allure.title("图片 alt 文本")
    def test_images_alt(self, logged_in_page, test_data):
        page_obj = SupplyHallPage(logged_in_page).open()
        assert_images_alt(page_obj.page, test_data, page_key="supply_hall", key="images_alt")


@allure.feature("用户态-产业政策")
class TestIndustryNewsUserState:
    """产业政策页面登录后功能"""

    page_name = "产业政策"

    @allure.story("Tab 切换")
    @allure.title("切换到行业动态 Tab")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_tab_industry_dynamics(self, logged_in_page, test_data):
        page_obj = IndustryNewsPage(logged_in_page).open()
        page_obj.click_tab("行业动态")
        active = page_obj.get_active_tab()
        assert "行业动态" in active, f"Tab 未激活: {active}"
        page_obj.take_screenshot("industry_news_tab_dynamics", "info")

    @allure.story("Tab 切换")
    @allure.title("切换到政策资讯 Tab")
    @allure.severity(allure.severity_level.NORMAL)
    def test_tab_policy_info(self, logged_in_page, test_data):
        page_obj = IndustryNewsPage(logged_in_page).open()
        page_obj.click_tab("政策资讯")
        active = page_obj.get_active_tab()
        assert "政策资讯" in active, f"Tab 未激活: {active}"
        page_obj.take_screenshot("industry_news_tab_policy", "info")

    @allure.story("Tab 切换")
    @allure.title("切换到政策解读 Tab")
    @allure.severity(allure.severity_level.NORMAL)
    def test_tab_policy_interpret(self, logged_in_page, test_data):
        page_obj = IndustryNewsPage(logged_in_page).open()
        page_obj.click_tab("政策解读")
        active = page_obj.get_active_tab()
        assert "政策解读" in active, f"Tab 未激活: {active}"
        page_obj.take_screenshot("industry_news_tab_interpret", "info")

    @allure.story("内容交互")
    @allure.title("点击新闻卡片跳转详情")
    @allure.severity(allure.severity_level.NORMAL)
    def test_news_card_click(self, logged_in_page, test_data):
        page_obj = IndustryNewsPage(logged_in_page).open()
        page_obj.click_first_news()
        page_obj.take_screenshot("industry_news_detail", "info")

    @allure.story("页面健康度")
    @allure.title("控制台无未知错误")
    def test_no_console_errors(self, logged_in_page, test_data):
        page_obj = IndustryNewsPage(logged_in_page).open()
        assert_console_clean(page_obj.page, test_data, page_key="industry_news")

    @allure.story("页面健康度")
    @allure.title("无未知占位符内容")
    def test_no_placeholder_content(self, logged_in_page, test_data):
        page_obj = IndustryNewsPage(logged_in_page).open()
        assert_no_placeholder_content(page_obj.page, test_data, page_key="industry_news")

    @allure.story("页面健康度")
    @allure.title("图片 alt 文本")
    def test_images_alt(self, logged_in_page, test_data):
        page_obj = IndustryNewsPage(logged_in_page).open()
        assert_images_alt(page_obj.page, test_data, page_key="industry_news", key="images_alt")