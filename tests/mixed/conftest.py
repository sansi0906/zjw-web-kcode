"""混合链路试验 fixtures：统一创建/清理测试数据，保证失败也不污染环境。"""
from __future__ import annotations

import pytest

from config.settings import settings
from tests.mixed.accounts import ACCOUNTS
from tests.mixed.chain_support import (
    ChainApi,
    cleanup,
    cleanup_association_with_user,
    cleanup_enterprise_account,
    connect_db,
    create_association_with_user,
    create_enterprise_account,
    create_temp_association,
    create_temp_enterprise,
)


@pytest.fixture(scope="session")
def chain_api() -> ChainApi:
    return ChainApi()


@pytest.fixture()
def admin_token(chain_api: ChainApi) -> str:
    """单会话 token：后台 UI 登录会刷新同一账号 token，必须按用例重新登录。"""
    return chain_api.login()


@pytest.fixture()
def operator_token(chain_api: ChainApi) -> str:
    """平台运营账号（type=1），用于平台审核和新增协会；按用例登录避免被 UI 会话刷新。"""
    return chain_api.login(settings.account_operator or settings.test_account)


ROLE_MOBILES = {
    "operator": ACCOUNTS["platform_operator"]["mobile"],
    "association": ACCOUNTS["association_admin"]["mobile"],
    "enterprise": ACCOUNTS["enterprise_admin"]["mobile"],
    "admin": ACCOUNTS["super_admin"]["mobile"],
    "gov": ACCOUNTS["government"]["mobile"],
}


@pytest.fixture(scope="session")
def fixed_accounts() -> dict:
    """只读的固定账号清单，供需要按角色取号的用例直接引用。"""
    return ACCOUNTS


@pytest.fixture()
def role_tokens(chain_api: ChainApi) -> dict[str, str]:
    """五角色 API token，按用例重新登录；后台 UI 登录会刷新同账号单会话 token。"""
    return {role: chain_api.login(mobile) for role, mobile in ROLE_MOBILES.items()}


@pytest.fixture(scope="session")
def db():
    conn = connect_db()
    yield conn
    conn.close()


@pytest.fixture()
def temp_enterprise(db):
    item = create_temp_enterprise(db, "企业")
    try:
        yield item
    finally:
        cleanup(db, enterprise_ids=[item["id"]])


@pytest.fixture()
def temp_association(db):
    item = create_temp_association(db, "协会")
    try:
        yield item
    finally:
        cleanup(db, ass_ids=[item["id"]])


@pytest.fixture()
def temp_association_user(chain_api, operator_token, db):
    """真实接口创建协会 + type=2 协会账号，测试结束删除用户/组织/协会。"""
    item = create_association_with_user(chain_api, operator_token, db, "角色")
    try:
        yield item
    finally:
        cleanup_association_with_user(db, item)


@pytest.fixture()
def temp_enterprise_user(db):
    """临时企业 + type=0 企业账号，供平台审核通过时写权限。"""
    item = create_temp_enterprise(db, "审核")
    uid = create_enterprise_account(db, item)
    try:
        yield {**item, "user_id": uid}
    finally:
        cleanup_enterprise_account(db, item, uid)
        cleanup(db, enterprise_ids=[item["id"]])
