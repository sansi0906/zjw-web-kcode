# -*- coding: utf-8 -*-
"""供应租售两段审核状态机（协会审核 -> 平台发布），可提交版本。

链路：
    企业新增 -> 协会 review_pass -> 平台 release -> 下架 -> 重新发布 -> 置顶（仅出售）
    -> 删除

只在内网测试环境执行；所有数据带 AUTOTEST 前缀，接口删除失败时按 ID 硬删除兜底。
"""
from __future__ import annotations

import time
from typing import Any

import allure
import pytest

from support.case_ids import case_seq
from tests.mixed.chain_support import (
    ChainApi,
    business_ok,
    connect_db,
    db_row,
    db_scalar,
)

pytestmark = [pytest.mark.regression, pytest.mark.serial]

ENTERPRISE_MOBILE = "17412340004"
ASSOCIATION_MOBILE = "17412341991"
PLATFORM_MOBILE = "17412340002"
ADMIN_MOBILE = "17412340001"

ENTERPRISE_ID = 179696095229104806
ASS_ID = 20000

EQUIPMENT_CATEGORY = 3000332
EQUIPMENT_BRAND = 2229083037780541440
EQUIPMENT_UNIT = 2229084259472244736
MATERIAL_CATEGORY = 3000016
MATERIAL_BRAND = 2229119249555783680
MATERIAL_UNIT = 2229117254090489856


def _tag() -> str:
    return f"{int(time.time() * 1000) % 100_000_000:08d}"


def _delete_row(db, table: str, row_id: int | None) -> None:
    if row_id:
        with db.cursor() as cur:
            cur.execute(f"delete from {table} where id=%s", (row_id,))


def _latest_id(db, table: str, title: str) -> int | None:
    return db_scalar(
        db,
        f"select id from {table} where enterprise_id=%s and title=%s "
        "and deleted=0 order by create_time desc limit 1",
        (ENTERPRISE_ID, title),
    )


def _assert_state(
    db,
    table: str,
    row_id: int,
    status: str,
    review_status: str,
) -> None:
    row = db_row(db, f"select status,review_status from {table} where id=%s", (row_id,))
    assert row and row["status"] == status and row["review_status"] == review_status, row


def _equipment_payload(tag: str, rent: bool) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "title": f"AUTOTEST_{'设备租赁' if rent else '设备出售'}_{tag}",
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


def _material_payload(tag: str, rent: bool) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "title": f"AUTOTEST_{'建材租赁' if rent else '建材出售'}_{tag}",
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


def _run_chain(
    *,
    table: str,
    base_path: str,
    payload: dict[str, Any],
    support_top: bool,
) -> None:
    api = ChainApi()
    enterprise = api.login(ENTERPRISE_MOBILE)
    association = api.login(ASSOCIATION_MOBILE)
    platform = api.login(PLATFORM_MOBILE)
    admin = api.login(ADMIN_MOBILE)
    db = connect_db()
    row_id: int | None = None
    try:
        resp, body = api.call("POST", base_path, token=enterprise, json_body=payload)
        assert resp.status_code == 200 and business_ok(body), f"新增失败: {body}"
        row_id = _latest_id(db, table, payload["title"])
        assert row_id, f"{table} 新增后未落库"
        _assert_state(db, table, row_id, "wait_audit", "wait_review")

        resp, body = api.call(
            "POST",
            f"{base_path}/review",
            token=association,
            json_body={
                "id": row_id,
                "reviewStatus": "review_pass",
                "remark": "AUTOTEST 协会通过",
            },
        )
        assert business_ok(body), f"协会审核失败: {body}"
        _assert_state(db, table, row_id, "wait_audit", "review_pass")

        resp, body = api.call(
            "POST",
            f"{base_path}/review",
            token=platform,
            json_body={
                "id": row_id,
                "reviewStatus": "release",
                "remark": "AUTOTEST 平台发布",
            },
        )
        assert business_ok(body), f"平台发布失败: {body}"
        _assert_state(db, table, row_id, "release", "review_pass")

        resp, body = api.call("PUT", f"{base_path}/{row_id}/take-down", token=admin)
        assert business_ok(body), f"下架失败: {body}"
        _assert_state(db, table, row_id, "off_shelf", "review_pass")

        resp, body = api.call("PUT", f"{base_path}/{row_id}/republish", token=enterprise)
        assert business_ok(body), f"重新发布失败: {body}"
        _assert_state(db, table, row_id, "wait_audit", "wait_review")

        avatar = f"/upload/autotest-avatar-{row_id}.png"
        resp, body = api.call(
            "PUT",
            f"{base_path}/{row_id}/change-avatar",
            token=admin,
            params={"avatarPath": avatar},
        )
        assert business_ok(body), f"更换封面失败: {body}"
        row = db_row(db, f"select avatar from {table} where id=%s", (row_id,))
        assert row["avatar"] == avatar, row

        if support_top:
            resp, body = api.call(
                "POST",
                f"{base_path}/top/{row_id}",
                token=admin,
                params={"homeTop": 1, "supplyTop": 1},
            )
            assert business_ok(body), f"置顶失败: {body}"
            row = db_row(
                db,
                f"select home_top,supply_top from {table} where id=%s",
                (row_id,),
            )
            assert int(row["home_top"]) == 1 and int(row["supply_top"]) == 1, row

        resp, body = api.call("DELETE", f"{base_path}/{row_id}", token=admin)
        assert business_ok(body), f"删除失败: {body}"
        deleted = db_row(db, f"select deleted from {table} where id=%s", (row_id,))
        assert int(deleted["deleted"]) == 1, deleted
        row_id = None
    finally:
        _delete_row(db, table, row_id)
        db.close()


@allure.epic("供应大厅")
@allure.feature("租售两段审核")
@allure.title("设备出售：企业新增 -> 协会审核 -> 平台发布 -> 下架 -> 重发 -> 置顶")
@case_seq(["API-177"], module="供应租售两段审核状态机", layer="code")
@pytest.mark.endpoint("POST", "/equipment-sale")
@pytest.mark.endpoint("POST", "/equipment-sale/review")
@pytest.mark.endpoint("POST", "/equipment-sale/top/{id}")
@pytest.mark.endpoint("PUT", "/equipment-sale/{ids}/take-down")
@pytest.mark.endpoint("PUT", "/equipment-sale/{ids}/republish")
@pytest.mark.endpoint("PUT", "/equipment-sale/{id}/change-avatar")
@pytest.mark.endpoint("DELETE", "/equipment-sale/{ids}")
def test_equipment_sale_association_then_platform() -> None:
    _run_chain(
        table="equipment",
        base_path="/equipment-sale",
        payload=_equipment_payload(_tag(), rent=False),
        support_top=True,
    )


@allure.epic("供应大厅")
@allure.feature("租售两段审核")
@allure.title("设备租赁：企业新增 -> 协会审核 -> 平台发布 -> 下架 -> 重发")
@case_seq(["API-178"], module="供应租售两段审核状态机", layer="code")
@pytest.mark.endpoint("POST", "/equipment-rent")
@pytest.mark.endpoint("POST", "/equipment-rent/review")
@pytest.mark.endpoint("PUT", "/equipment-rent/{ids}/take-down")
@pytest.mark.endpoint("PUT", "/equipment-rent/{ids}/republish")
@pytest.mark.endpoint("PUT", "/equipment-rent/{id}/change-avatar")
@pytest.mark.endpoint("DELETE", "/equipment-rent/{ids}")
def test_equipment_rent_association_then_platform() -> None:
    _run_chain(
        table="equipment",
        base_path="/equipment-rent",
        payload=_equipment_payload(_tag(), rent=True),
        support_top=False,
    )


@allure.epic("供应大厅")
@allure.feature("租售两段审核")
@allure.title("建材出售：企业新增 -> 协会审核 -> 平台发布 -> 下架 -> 重发 -> 置顶")
@case_seq(["API-179"], module="供应租售两段审核状态机", layer="code")
@pytest.mark.endpoint("POST", "/material-sale")
@pytest.mark.endpoint("POST", "/material-sale/review")
@pytest.mark.endpoint("POST", "/material-sale/top/{id}")
@pytest.mark.endpoint("PUT", "/material-sale/{ids}/take-down")
@pytest.mark.endpoint("PUT", "/material-sale/{ids}/republish")
@pytest.mark.endpoint("PUT", "/material-sale/{id}/change-avatar")
@pytest.mark.endpoint("DELETE", "/material-sale/{ids}")
def test_material_sale_association_then_platform() -> None:
    _run_chain(
        table="material",
        base_path="/material-sale",
        payload=_material_payload(_tag(), rent=False),
        support_top=True,
    )


@allure.epic("供应大厅")
@allure.feature("租售两段审核")
@allure.title("建材租赁：企业新增 -> 协会审核 -> 平台发布 -> 下架 -> 重发")
@case_seq(["API-180"], module="供应租售两段审核状态机", layer="code")
@pytest.mark.endpoint("POST", "/material-rent")
@pytest.mark.endpoint("POST", "/material-rent/review")
@pytest.mark.endpoint("PUT", "/material-rent/{ids}/take-down")
@pytest.mark.endpoint("PUT", "/material-rent/{ids}/republish")
@pytest.mark.endpoint("PUT", "/material-rent/{id}/change-avatar")
@pytest.mark.endpoint("DELETE", "/material-rent/{ids}")
def test_material_rent_association_then_platform() -> None:
    _run_chain(
        table="material",
        base_path="/material-rent",
        payload=_material_payload(_tag(), rent=True),
        support_top=False,
    )


@allure.epic("供应大厅")
@allure.feature("租售两段审核")
@allure.title("建材出售：平台下架后重新发布被服务层拒绝（BUG-050）")
@case_seq(["API-206"], module="供应租售两段审核状态机", layer="code")
@pytest.mark.endpoint("POST", "/material-sale")
@pytest.mark.endpoint("POST", "/material-sale/review")
@pytest.mark.endpoint("PUT", "/material-sale/{ids}/take-down")
@pytest.mark.endpoint("PUT", "/material-sale/{ids}/republish")
@pytest.mark.known_bug(
    "BUG-050",
    reason="后台对平台账号展示重新发布按钮，但 MaterialServiceImpl.republish 仅允许企业用户，返回 400101",
)
def test_material_sale_platform_republish_rejected() -> None:
    api = ChainApi()
    enterprise = api.login(ENTERPRISE_MOBILE)
    association = api.login(ASSOCIATION_MOBILE)
    platform = api.login(PLATFORM_MOBILE)
    db = connect_db()
    payload = _material_payload(_tag(), rent=False)
    row_id: int | None = None
    try:
        _, body = api.call("POST", "/material-sale", token=enterprise, json_body=payload)
        assert business_ok(body), f"新增失败: {body}"
        row_id = _latest_id(db, "material", payload["title"])
        assert row_id, "material 新增后未落库"

        _, body = api.call(
            "POST",
            "/material-sale/review",
            token=association,
            json_body={"id": row_id, "reviewStatus": "review_pass", "remark": "AUTOTEST 协会通过"},
        )
        assert business_ok(body), f"协会审核失败: {body}"
        _, body = api.call(
            "POST",
            "/material-sale/review",
            token=platform,
            json_body={"id": row_id, "reviewStatus": "release", "remark": "AUTOTEST 平台发布"},
        )
        assert business_ok(body), f"平台发布失败: {body}"
        _assert_state(db, "material", row_id, "release", "review_pass")

        _, body = api.call("PUT", f"/material-sale/{row_id}/take-down", token=platform)
        assert business_ok(body), f"平台下架失败: {body}"
        _assert_state(db, "material", row_id, "off_shelf", "review_pass")

        _, body = api.call("PUT", f"/material-sale/{row_id}/republish", token=platform)
        assert business_ok(body), f"平台重新发布应成功: {body}"
        _assert_state(db, "material", row_id, "wait_audit", "wait_review")
    finally:
        _delete_row(db, "material", row_id)
        db.close()
