# -*- coding: utf-8 -*-
"""全量映射发现的权限缺口与低风险只读验证。

覆盖：
- 岗位管理 page 期望超管可用（当前 403，BUG-048，xfail），write 5 个端点当前 403 作为守卫；
- 交易线索 detail 已有 BUG-016 用例，本文件不重复；
- 修改密码错误原密码被拒绝且数据库密码不变；
- 省市区 province-city 因缓存名含下划线固定 400101（已登记缺陷）。

不做任何有效写操作：岗位写接口使用不存在的 ID 和空 body，当前在权限层即被拒绝。
"""
from __future__ import annotations

import allure
import pytest

from config.settings import settings
from support.case_ids import case_seq
from tests.mixed.chain_support import ChainApi, business_ok, connect_db, db_row

pytestmark = [pytest.mark.regression, pytest.mark.serial]

ADMIN_MOBILE = "17412340001"
ADMIN_USER_ID = 179696081578156001
MISSING_ID = 999999999999999999


def _login_admin() -> tuple[ChainApi, str]:
    if settings.readonly or not settings.api_base:
        pytest.skip("只读模式或未配置测试环境 API")
    api = ChainApi()
    return api, api.login(ADMIN_MOBILE)


def _assert_forbidden(body: dict, action: str) -> None:
    assert str(body.get("code")) == "403", f"{action} 未被拒绝: {body}"


@allure.title("岗位管理：超管应能访问 page（当前 403，BUG-048）")
@case_seq(["API-193"], module="权限缺口扫描", layer="code")
@pytest.mark.known_bug(
    "BUG-048",
    reason="sys:post:* 权限未配置到任何菜单，超管也拿不到，岗位管理整块不可达",
)
@pytest.mark.endpoint("GET", "/sys/post/page")
@pytest.mark.endpoint("GET", "/sys/post/{id}")
def test_sys_post_read_expected_available() -> None:
    api, token = _login_admin()

    resp, body = api.call("GET", "/sys/post/page", token=token, params={"page": 1, "limit": 5})
    assert resp.status_code == 200, resp.text[:300]
    assert business_ok(body), body

    resp, body = api.call("GET", f"/sys/post/{MISSING_ID}", token=token)
    assert resp.status_code == 200, resp.text[:300]
    assert business_ok(body) or str(body.get("code")) in {"400101", "500101"}, body


@allure.title("岗位管理：超管调用新增/修改/删除也被拒绝")
@case_seq(["API-194"], module="权限缺口扫描", layer="code")
@pytest.mark.endpoint("POST", "/sys/post")
@pytest.mark.endpoint("PUT", "/sys/post/{id}")
@pytest.mark.endpoint("DELETE", "/sys/post/{id}")
def test_sys_post_write_denied_for_super_admin() -> None:
    api, token = _login_admin()

    resp, body = api.call("POST", "/sys/post", token=token, json_body={})
    assert resp.status_code == 200, resp.text[:300]
    _assert_forbidden(body, "POST /sys/post")

    resp, body = api.call("PUT", f"/sys/post/{MISSING_ID}", token=token, json_body={})
    assert resp.status_code == 200, resp.text[:300]
    _assert_forbidden(body, "PUT /sys/post/{id}")

    resp, body = api.call("DELETE", f"/sys/post/{MISSING_ID}", token=token)
    assert resp.status_code == 200, resp.text[:300]
    _assert_forbidden(body, "DELETE /sys/post/{id}")


@allure.title("修改密码：错误原密码被拒绝且密码不变")
@case_seq(["API-195"], module="系统基础读写", layer="code")
@pytest.mark.endpoint("PUT", "/sys/user/password")
def test_change_password_rejects_wrong_old_password() -> None:
    api, token = _login_admin()
    db = connect_db()
    try:
        before = db_row(db, "select password from sys_user where id=%s", (ADMIN_USER_ID,))
        assert before, "管理员用户不存在"
        resp, body = api.call(
            "PUT",
            "/sys/user/password",
            token=token,
            json_body={"password": "__autotest_wrong__", "newPassword": "Autotest@123"},
        )
        assert resp.status_code == 200, resp.text[:300]
        assert str(body.get("code")) == "400101", body
        assert "原密码不正确" in str(body.get("msg")), body
        after = db_row(db, "select password from sys_user where id=%s", (ADMIN_USER_ID,))
        assert before == after, "错误原密码请求改动了数据库密码"
    finally:
        db.close()


@allure.title("省市区 province-city：缓存名下划线导致固定 400101")
@case_seq(["API-196"], module="系统基础读写", layer="code")
@pytest.mark.known_bug(
    "BUG-047",
    reason="缓存名 province_city_10m_30m_1024 被 CacheManager 按 _ 拆分，city 被当作 TTL，接口固定 400101",
)
@pytest.mark.endpoint("GET", "/sys/area/tree/province-city")
def test_area_province_city_cache_name_bug() -> None:
    api, token = _login_admin()
    resp, body = api.call("GET", "/sys/area/tree/province-city", token=token)
    assert resp.status_code == 200, resp.text[:300]
    assert business_ok(body), body
