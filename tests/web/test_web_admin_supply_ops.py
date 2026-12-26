# -*- coding: utf-8 -*-
"""管理后台建材出售：平台下架/重新发布 -> 接口 -> 数据库 -> 官网供应大厅。

只在内网测试环境执行。种子数据由 API 创建，标题统一 ``AUTOTEST_`` 前缀，
结束时按主键硬删除；不修改固定企业、协会和已有建材记录。
"""
from __future__ import annotations

import time
from typing import Any
from urllib.parse import quote, urlparse

import allure
import pytest
from playwright.sync_api import Page, expect

from config.settings import settings
from pages.components.supply_hall import SITE, SupplyList
from support.case_ids import case
from support.login import login
from tests.mixed.chain_support import (
    ChainApi,
    business_ok,
    connect_db,
    db_row,
    db_scalar,
)

pytestmark = [
    pytest.mark.web,
    pytest.mark.interaction,
    pytest.mark.regression,
    pytest.mark.serial,
    pytest.mark.skipif(settings.readonly, reason="只读模式跳过后台建材写链路"),
]

MANAGER = f"{settings.base_url.rstrip('/')}/zjw-manager-web"
MATERIAL_ROUTE = "buildingMaterialsManagement/buildingMaterialsSale/index"
MATERIAL_RENT_ROUTE = "buildingMaterialsManagement/buildingMaterialsRent/index"
EQUIPMENT_ROUTE = "equipmentManagement/equipmentSale/index"
EQUIPMENT_RENT_ROUTE = "equipmentManagement/equipmentRent/index"

ENTERPRISE_MOBILE = "17412340004"
ASSOCIATION_MOBILE = "17412341991"
PLATFORM_MOBILE = "17412340002"
ASS_ID = 20000

MATERIAL_CATEGORY = 3000016
MATERIAL_BRAND = 2229119249555783680
MATERIAL_UNIT = 2229117254090489856
EQUIPMENT_CATEGORY = 3000332
EQUIPMENT_BRAND = 2229083037780541440
EQUIPMENT_UNIT = 2229084259472244736
SALE_SEARCH = "/supplyHall/search?productType=building_materials&rentalStatus=sale"
MATERIAL_RENT_SEARCH = "/supplyHall/search?productType=building_materials&rentalStatus=rent"
EQUIPMENT_SALE_SEARCH = "/supplyHall/search?productType=equipment&rentalStatus=sale"
EQUIPMENT_RENT_SEARCH = "/supplyHall/search?productType=equipment&rentalStatus=rent"


def _tag() -> str:
    return f"{int(time.time() * 1000) % 100_000_000:08d}"


def _material_payload(tag: str, rent: bool = False) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "title": f"AUTOTEST_{'建材出租' if rent else '建材出售'}后台_{tag}",
        "categoryId": MATERIAL_CATEGORY,
        "brandId": MATERIAL_BRAND,
        "unitId": MATERIAL_UNIT,
        "price": "500",
        "specificationModel": "AUTOTEST-规格",
        "minOrderQuantity": 1,
        "province": "120000",
        "city": "120100",
        "district": "120101",
        "specificAddress": "AUTOTEST 地址",
        "productDescription": "AUTOTEST 建材描述",
        "tags": ["AUTOTEST"],
        "targetLocation": ["120101"],
        "introImages": ["/upload/autotest-material.png"],
        "servicePhone": "13800000000",
        "assId": ASS_ID,
    }
    if rent:
        payload.update(
            customization="支持定制",
            serviceItem="AUTOTEST 服务项目",
            transportMode="汽运",
            rentalMethod="按天",
            rentableLocation=["120101"],
        )
    return payload


def _equipment_payload(tag: str, rent: bool = False) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "title": f"AUTOTEST_{'设备出租' if rent else '设备出售'}后台_{tag}",
        "categoryId": EQUIPMENT_CATEGORY,
        "brandId": EQUIPMENT_BRAND,
        "price": "1000",
        "unitId": EQUIPMENT_UNIT,
        "factoryDate": "2026-01-01",
        "province": "120000",
        "city": "120100",
        "district": "120101",
        "specificAddress": "AUTOTEST 地址",
        "specificationModel": "AUTOTEST-型号",
        "vehicleWeight": 1000,
        "targetLocation": ["120101"],
        "newOldDegree": "100",
        "salesVolume": 0,
        "productDescription": "AUTOTEST 设备描述",
        "tags": ["AUTOTEST"],
        "introImages": ["/upload/autotest-equipment.png"],
        "renderings": ["/upload/autotest-equipment.png"],
        "servicePhone": "13800000000",
        "assId": ASS_ID,
    }
    if rent:
        payload["rentalMethod"] = "按天"
        payload["rentableLocation"] = ["120101"]
    return payload


def _seed_released_material(db, title: str, rent: bool = False) -> int:
    api = ChainApi()
    enterprise = api.login(ENTERPRISE_MOBILE)
    association = api.login(ASSOCIATION_MOBILE)
    platform = api.login(PLATFORM_MOBILE)
    base = "/material-rent" if rent else "/material-sale"
    _, body = api.call(
        "POST",
        base,
        token=enterprise,
        json_body=_material_payload(title.rsplit("_", 1)[-1], rent=rent),
    )
    assert business_ok(body), f"建材新增失败: {body}"
    row_id = db_scalar(
        db,
        "select id from material where title=%s and deleted=0 order by create_time desc limit 1",
        (title,),
    )
    assert row_id, "建材新增后未落库"
    for token, review_status in ((association, "review_pass"), (platform, "release")):
        _, body = api.call(
            "POST",
            f"{base}/review",
            token=token,
            json_body={"id": row_id, "reviewStatus": review_status, "remark": "AUTOTEST 后台下架种子"},
        )
        assert business_ok(body), f"建材审核失败: {body}"
    row = db_row(db, "select status,review_status from material where id=%s", (row_id,))
    assert row["status"] == "release" and row["review_status"] == "review_pass", row
    return int(row_id)


def _seed_released_equipment(db, title: str, rent: bool = False) -> int:
    api = ChainApi()
    enterprise = api.login(ENTERPRISE_MOBILE)
    association = api.login(ASSOCIATION_MOBILE)
    platform = api.login(PLATFORM_MOBILE)
    base = "/equipment-rent" if rent else "/equipment-sale"
    _, body = api.call(
        "POST",
        base,
        token=enterprise,
        json_body=_equipment_payload(title.rsplit("_", 1)[-1], rent=rent),
    )
    assert business_ok(body), f"设备新增失败: {body}"
    row_id = db_scalar(
        db,
        "select id from equipment where title=%s and deleted=0 order by create_time desc limit 1",
        (title,),
    )
    assert row_id, "设备新增后未落库"
    for token, review_status in ((association, "review_pass"), (platform, "release")):
        _, body = api.call(
            "POST",
            f"{base}/review",
            token=token,
            json_body={"id": row_id, "reviewStatus": review_status, "remark": "AUTOTEST 后台下架种子"},
        )
        assert business_ok(body), f"设备审核失败: {body}"
    row = db_row(db, "select status,review_status from equipment where id=%s", (row_id,))
    assert row["status"] == "release" and row["review_status"] == "review_pass", row
    return int(row_id)


def _open_manager(page: Page, route: str) -> None:
    page.goto(f"{MANAGER}/#{route}", wait_until="domcontentloaded", timeout=45000)
    expect(page.locator(".el-table").first).to_be_visible(timeout=30000)


def _search_material(page: Page, title: str) -> None:
    search = page.locator('input[placeholder="请输入关键词"]').first
    expect(search).to_be_visible(timeout=15000)
    search.fill(title)
    page.get_by_role("button", name="查询", exact=True).click()
    row = page.locator(".el-table__body-wrapper tbody tr").filter(has_text=title).first
    expect(row).to_be_visible(timeout=20000)


def _confirm_box(page: Page) -> None:
    box = page.locator(".el-message-box").first
    expect(box).to_be_visible(timeout=10000)
    box.get_by_role("button", name="确定", exact=True).click()


def _response_matcher(method: str, path: str):
    def _match(response) -> bool:
        return response.request.method == method and urlparse(response.url).path.rstrip("/").endswith(path)

    return _match


def _assert_public_visible(page: Page, search_path: str, title: str, visible: bool) -> None:
    page.goto(
        f"{settings.base_url.rstrip('/')}{search_path}&keyword={quote(title)}",
        wait_until="domcontentloaded",
        timeout=45000,
    )
    lst = SupplyList(page, SITE).ready()
    matched = any(title[:10] in t for t in lst.titles())
    assert matched is visible, f"官网供应大厅标题可见性不符({visible}): {lst.titles()[:5]}"


@allure.epic("管理后台")
@allure.feature("建材出售写链路")
@allure.title("PERM-109 平台后台建材出售：下架 -> 官网消失 -> 重新发布 -> 数据库待审")
@case("PERM-109", module="管理后台建材出售", layer="flow")
@pytest.mark.endpoint("POST", "/material-sale")
@pytest.mark.endpoint("POST", "/material-sale/review")
@pytest.mark.endpoint("PUT", "/material-sale/{ids}/take-down")
@pytest.mark.endpoint("PUT", "/material-sale/{ids}/republish")
def test_material_sale_admin_shelf(page: Page) -> None:
    db = connect_db()
    tag = _tag()
    title = f"AUTOTEST_建材出售后台_{tag}"
    row_id: int | None = None
    try:
        row_id = _seed_released_material(db, title)
        _assert_public_visible(page, SALE_SEARCH, title, True)

        page.goto(settings.base_url, wait_until="domcontentloaded", timeout=40000)
        page.wait_for_selector(".user-card", timeout=20000)
        login(page, account=PLATFORM_MOBILE)
        _open_manager(page, MATERIAL_ROUTE)
        _search_material(page, title)
        row = page.locator(".el-table__body-wrapper tbody tr").filter(has_text=title).first

        with page.expect_response(_response_matcher("PUT", f"/material-sale/{row_id}/take-down")) as info:
            row.get_by_role("button", name="下架", exact=True).click()
            _confirm_box(page)
        assert info.value.status == 200, f"下架 HTTP {info.value.status}"
        assert business_ok(info.value.json()), f"下架业务失败: {info.value.text()[:500]}"
        off = db_row(db, "select status,review_status from material where id=%s", (row_id,))
        assert off["status"] == "off_shelf" and off["review_status"] == "review_pass", off

        _assert_public_visible(page, SALE_SEARCH, title, False)

        # 平台账号能下架，但服务层 republish 只允许企业用户（BUG-050），
        # 因此重新发布按真实可用角色走企业后台；平台按钮不一致由 API-206 固化。
        page.evaluate("() => localStorage.clear()")
        page.goto(settings.base_url, wait_until="domcontentloaded", timeout=40000)
        page.wait_for_selector(".user-card", timeout=20000)
        login(page, account=ENTERPRISE_MOBILE)
        _open_manager(page, MATERIAL_ROUTE)
        _search_material(page, title)
        row = page.locator(".el-table__body-wrapper tbody tr").filter(has_text=title).first
        with page.expect_response(_response_matcher("PUT", f"/material-sale/{row_id}/republish")) as info:
            row.get_by_role("button", name="重新发布", exact=True).click()
            _confirm_box(page)
        assert info.value.status == 200, f"重新发布 HTTP {info.value.status}"
        assert business_ok(info.value.json()), f"重新发布业务失败: {info.value.text()[:500]}"
        republished = db_row(db, "select status,review_status from material where id=%s", (row_id,))
        assert republished["status"] == "wait_audit" and republished["review_status"] == "wait_review", republished

        _assert_public_visible(page, SALE_SEARCH, title, False)
    finally:
        if row_id:
            with db.cursor() as cur:
                cur.execute("delete from material where id=%s", (row_id,))
        db.close()


@allure.epic("管理后台")
@allure.feature("设备出售写链路")
@allure.title("PERM-111 平台后台设备出售：下架 -> 官网消失 -> 企业重新发布 -> 数据库待审")
@case("PERM-111", module="管理后台设备出售", layer="flow")
@pytest.mark.endpoint("POST", "/equipment-sale")
@pytest.mark.endpoint("POST", "/equipment-sale/review")
@pytest.mark.endpoint("PUT", "/equipment-sale/{ids}/take-down")
@pytest.mark.endpoint("PUT", "/equipment-sale/{ids}/republish")
def test_equipment_sale_admin_shelf(page: Page) -> None:
    db = connect_db()
    tag = _tag()
    title = f"AUTOTEST_设备出售后台_{tag}"
    row_id: int | None = None
    try:
        row_id = _seed_released_equipment(db, title)
        _assert_public_visible(page, EQUIPMENT_SALE_SEARCH, title, True)

        page.goto(settings.base_url, wait_until="domcontentloaded", timeout=40000)
        page.wait_for_selector(".user-card", timeout=20000)
        login(page, account=PLATFORM_MOBILE)
        _open_manager(page, EQUIPMENT_ROUTE)
        _search_material(page, title)
        row = page.locator(".el-table__body-wrapper tbody tr").filter(has_text=title).first

        with page.expect_response(_response_matcher("PUT", f"/equipment-sale/{row_id}/take-down")) as info:
            row.get_by_role("button", name="下架", exact=True).click()
            _confirm_box(page)
        assert info.value.status == 200, f"下架 HTTP {info.value.status}"
        assert business_ok(info.value.json()), f"下架业务失败: {info.value.text()[:500]}"
        off = db_row(db, "select status,review_status from equipment where id=%s", (row_id,))
        assert off["status"] == "off_shelf" and off["review_status"] == "review_pass", off

        _assert_public_visible(page, EQUIPMENT_SALE_SEARCH, title, False)

        page.evaluate("() => localStorage.clear()")
        page.goto(settings.base_url, wait_until="domcontentloaded", timeout=40000)
        page.wait_for_selector(".user-card", timeout=20000)
        login(page, account=ENTERPRISE_MOBILE)
        _open_manager(page, EQUIPMENT_ROUTE)
        _search_material(page, title)
        row = page.locator(".el-table__body-wrapper tbody tr").filter(has_text=title).first
        with page.expect_response(_response_matcher("PUT", f"/equipment-sale/{row_id}/republish")) as info:
            row.get_by_role("button", name="重新发布", exact=True).click()
            _confirm_box(page)
        assert info.value.status == 200, f"重新发布 HTTP {info.value.status}"
        assert business_ok(info.value.json()), f"重新发布业务失败: {info.value.text()[:500]}"
        republished = db_row(db, "select status,review_status from equipment where id=%s", (row_id,))
        assert republished["status"] == "wait_audit" and republished["review_status"] == "wait_review", republished

        _assert_public_visible(page, EQUIPMENT_SALE_SEARCH, title, False)
    finally:
        if row_id:
            with db.cursor() as cur:
                cur.execute("delete from equipment where id=%s", (row_id,))
        db.close()


@allure.epic("管理后台")
@allure.feature("建材出租写链路")
@allure.title("PERM-112 平台后台建材出租：下架 -> 官网消失 -> 企业重新发布 -> 数据库待审")
@case("PERM-112", module="管理后台建材出租", layer="flow")
@pytest.mark.endpoint("POST", "/material-rent")
@pytest.mark.endpoint("POST", "/material-rent/review")
@pytest.mark.endpoint("PUT", "/material-rent/{ids}/take-down")
@pytest.mark.endpoint("PUT", "/material-rent/{ids}/republish")
def test_material_rent_admin_shelf(page: Page) -> None:
    db = connect_db()
    tag = _tag()
    title = f"AUTOTEST_建材出租后台_{tag}"
    row_id: int | None = None
    try:
        row_id = _seed_released_material(db, title, rent=True)
        _assert_public_visible(page, MATERIAL_RENT_SEARCH, title, True)

        page.goto(settings.base_url, wait_until="domcontentloaded", timeout=40000)
        page.wait_for_selector(".user-card", timeout=20000)
        login(page, account=PLATFORM_MOBILE)
        _open_manager(page, MATERIAL_RENT_ROUTE)
        _search_material(page, title)
        row = page.locator(".el-table__body-wrapper tbody tr").filter(has_text=title).first

        with page.expect_response(_response_matcher("PUT", f"/material-rent/{row_id}/take-down")) as info:
            row.get_by_role("button", name="下架", exact=True).click()
            _confirm_box(page)
        assert info.value.status == 200, f"下架 HTTP {info.value.status}"
        assert business_ok(info.value.json()), f"下架业务失败: {info.value.text()[:500]}"
        off = db_row(db, "select status,review_status from material where id=%s", (row_id,))
        assert off["status"] == "off_shelf" and off["review_status"] == "review_pass", off

        _assert_public_visible(page, MATERIAL_RENT_SEARCH, title, False)

        page.evaluate("() => localStorage.clear()")
        page.goto(settings.base_url, wait_until="domcontentloaded", timeout=40000)
        page.wait_for_selector(".user-card", timeout=20000)
        login(page, account=ENTERPRISE_MOBILE)
        _open_manager(page, MATERIAL_RENT_ROUTE)
        _search_material(page, title)
        row = page.locator(".el-table__body-wrapper tbody tr").filter(has_text=title).first
        with page.expect_response(_response_matcher("PUT", f"/material-rent/{row_id}/republish")) as info:
            row.get_by_role("button", name="重新发布", exact=True).click()
            _confirm_box(page)
        assert info.value.status == 200, f"重新发布 HTTP {info.value.status}"
        assert business_ok(info.value.json()), f"重新发布业务失败: {info.value.text()[:500]}"
        republished = db_row(db, "select status,review_status from material where id=%s", (row_id,))
        assert republished["status"] == "wait_audit" and republished["review_status"] == "wait_review", republished

        _assert_public_visible(page, MATERIAL_RENT_SEARCH, title, False)
    finally:
        if row_id:
            with db.cursor() as cur:
                cur.execute("delete from material where id=%s", (row_id,))
        db.close()


@allure.epic("管理后台")
@allure.feature("设备出租写链路")
@allure.title("PERM-113 平台后台设备出租：下架 -> 官网消失 -> 企业重新发布 -> 数据库待审")
@case("PERM-113", module="管理后台设备出租", layer="flow")
@pytest.mark.endpoint("POST", "/equipment-rent")
@pytest.mark.endpoint("POST", "/equipment-rent/review")
@pytest.mark.endpoint("PUT", "/equipment-rent/{ids}/take-down")
@pytest.mark.endpoint("PUT", "/equipment-rent/{ids}/republish")
def test_equipment_rent_admin_shelf(page: Page) -> None:
    db = connect_db()
    tag = _tag()
    title = f"AUTOTEST_设备出租后台_{tag}"
    row_id: int | None = None
    try:
        row_id = _seed_released_equipment(db, title, rent=True)
        _assert_public_visible(page, EQUIPMENT_RENT_SEARCH, title, True)

        page.goto(settings.base_url, wait_until="domcontentloaded", timeout=40000)
        page.wait_for_selector(".user-card", timeout=20000)
        login(page, account=PLATFORM_MOBILE)
        _open_manager(page, EQUIPMENT_RENT_ROUTE)
        _search_material(page, title)
        row = page.locator(".el-table__body-wrapper tbody tr").filter(has_text=title).first

        with page.expect_response(_response_matcher("PUT", f"/equipment-rent/{row_id}/take-down")) as info:
            row.get_by_role("button", name="下架", exact=True).click()
            _confirm_box(page)
        assert info.value.status == 200, f"下架 HTTP {info.value.status}"
        assert business_ok(info.value.json()), f"下架业务失败: {info.value.text()[:500]}"
        off = db_row(db, "select status,review_status from equipment where id=%s", (row_id,))
        assert off["status"] == "off_shelf" and off["review_status"] == "review_pass", off

        _assert_public_visible(page, EQUIPMENT_RENT_SEARCH, title, False)

        page.evaluate("() => localStorage.clear()")
        page.goto(settings.base_url, wait_until="domcontentloaded", timeout=40000)
        page.wait_for_selector(".user-card", timeout=20000)
        login(page, account=ENTERPRISE_MOBILE)
        _open_manager(page, EQUIPMENT_RENT_ROUTE)
        _search_material(page, title)
        row = page.locator(".el-table__body-wrapper tbody tr").filter(has_text=title).first
        with page.expect_response(_response_matcher("PUT", f"/equipment-rent/{row_id}/republish")) as info:
            row.get_by_role("button", name="重新发布", exact=True).click()
            _confirm_box(page)
        assert info.value.status == 200, f"重新发布 HTTP {info.value.status}"
        assert business_ok(info.value.json()), f"重新发布业务失败: {info.value.text()[:500]}"
        republished = db_row(db, "select status,review_status from equipment where id=%s", (row_id,))
        assert republished["status"] == "wait_audit" and republished["review_status"] == "wait_review", republished

        _assert_public_visible(page, EQUIPMENT_RENT_SEARCH, title, False)
    finally:
        if row_id:
            with db.cursor() as cur:
                cur.execute("delete from equipment where id=%s", (row_id,))
        db.close()
