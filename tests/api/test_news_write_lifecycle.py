# -*- coding: utf-8 -*-
"""新闻资讯完整写生命周期（API 侧，可提交）。

新增 -> 后台列表/数据库 -> 修改 -> 置顶/取消置顶 -> 禁用/启用 -> 删除。
公开列表只消费启用数据，因此启停断言走 /gw/news/pub/page。
只创建 AUTOTEST 临时新闻，结束按 id 硬删除。
"""

from __future__ import annotations

import time
from typing import Any

import allure
import pytest

from config.settings import settings
from support.case_ids import case
from tests.mixed.chain_support import ChainApi, business_ok, connect_db, db_row

pytestmark = [pytest.mark.aux, pytest.mark.regression, pytest.mark.serial]

ADMIN = "17412340001"
BASE = "/news"
PUBLIC = "/gw/news/pub/page"


def _uid() -> str:
    return f"{int(time.time() * 1000) % 100_000_000:08d}"


def _payload(title: str, intro: str) -> dict[str, Any]:
    return {
        "type": "policy_information",
        "title": title,
        "introduction": intro,
        "coverImg": "/common/zhengcezixun.png",
        "newsContent": f"<p>{title}</p>",
        "enabledStatus": 1,
        "topStatus": 0,
    }


def _public_total(api: ChainApi, title: str) -> int:
    resp, body = api.call(
        "GET",
        PUBLIC,
        params={"page": 1, "limit": 10, "title": title},
    )
    assert resp.status_code == 200 and business_ok(body), f"{PUBLIC} 查询失败: {body}"
    return int((body.get("data") or {}).get("total") or 0)


def _admin_row(api: ChainApi, token: str, title: str) -> dict[str, Any] | None:
    resp, body = api.call(
        "GET",
        f"{BASE}/page",
        token=token,
        params={"page": 1, "limit": 20, "title": title},
    )
    assert resp.status_code == 200 and business_ok(body), f"{BASE}/page 查询失败: {body}"
    rows = (body.get("data") or {}).get("list") or []
    for row in rows:
        if row.get("title") == title:
            return row
    return None


@pytest.fixture(scope="module")
def admin_api() -> tuple[ChainApi, str]:
    if settings.readonly:
        pytest.skip("只读模式跳过写生命周期")
    if not settings.api_base:
        pytest.skip("未配置 TEST_API_BASE")
    api = ChainApi()
    return api, api.login(ADMIN)


@allure.epic("内容中心")
@allure.feature("新闻资讯写生命周期")
@allure.title("API-216 新闻新增-修改-置顶-启停-删除")
@case("API-216", module="新闻资讯写生命周期", layer="code")
@pytest.mark.endpoint("POST", BASE)
@pytest.mark.endpoint("PUT", f"{BASE}/{{id}}")
@pytest.mark.endpoint("PUT", f"{BASE}/top/{{id}}/{{id}}")
@pytest.mark.endpoint("PUT", f"{BASE}/enable/{{id}}/{{id}}")
@pytest.mark.endpoint("DELETE", f"{BASE}/{{id}}")
def test_news_write_lifecycle(admin_api: tuple[ChainApi, str]) -> None:
    api, token = admin_api
    uid = _uid()
    title = f"AUTOTEST_NEWS_API_{uid}"
    edited_title = f"AUTOTEST_NEWS_API_{uid}_U"
    news_id: int | None = None
    db = connect_db()
    try:
        resp, body = api.call("POST", BASE, token=token, json_body=_payload(title, "自动化新闻简介"))
        assert resp.status_code == 200 and business_ok(body), f"新闻新增失败: {body}"
        assert _public_total(api, title) == 1, "新增启用新闻未进入公开列表"

        row = _admin_row(api, token, title)
        assert row and row.get("id"), f"新增后后台列表查不到: {title}"
        news_id = int(row["id"])
        db_created = db_row(
            db,
            "select id,type,title,introduction,enabled_status,top_status from news_info where id=%s",
            (news_id,),
        )
        assert db_created, "新增新闻未落库"
        assert db_created["type"] == "policy_information", db_created
        assert db_created["enabled_status"] == 1 and db_created["top_status"] == 0, db_created

        updated = _payload(edited_title, "自动化新闻简介改")
        resp, body = api.call("PUT", f"{BASE}/{news_id}", token=token, json_body=updated)
        assert resp.status_code == 200 and business_ok(body), f"新闻修改失败: {body}"
        db_updated = db_row(
            db,
            "select title,introduction from news_info where id=%s",
            (news_id,),
        )
        assert db_updated and db_updated["title"] == edited_title, db_updated
        assert db_updated["introduction"] == "自动化新闻简介改", db_updated
        assert _public_total(api, edited_title) == 1, "修改后的新闻未进入公开列表"

        for oper, expected in (("1", 1), ("0", 0)):
            resp, body = api.call("PUT", f"{BASE}/top/{news_id}/{oper}", token=token)
            assert resp.status_code == 200 and business_ok(body), f"置顶操作 {oper} 失败: {body}"
            db_state = db_row(db, "select top_status from news_info where id=%s", (news_id,))
            assert db_state and int(db_state["top_status"]) == expected, db_state

        for oper, expected in (("0", 0), ("1", 1)):
            resp, body = api.call("PUT", f"{BASE}/enable/{news_id}/{oper}", token=token)
            assert resp.status_code == 200 and business_ok(body), f"启停操作 {oper} 失败: {body}"
            db_state = db_row(db, "select enabled_status from news_info where id=%s", (news_id,))
            assert db_state and int(db_state["enabled_status"]) == expected, db_state
            assert _public_total(api, edited_title) == expected, "公开列表未跟随启用状态"

        resp, body = api.call("DELETE", f"{BASE}/{news_id}", token=token)
        assert resp.status_code == 200 and business_ok(body), f"新闻删除失败: {body}"
        deleted = db_row(db, "select id,deleted from news_info where id=%s", (news_id,))
        assert deleted and int(deleted["deleted"]) == 1, f"删除未逻辑标记: {deleted}"
        assert _public_total(api, edited_title) == 0, "删除后公开列表仍可见"
    finally:
        with db.cursor() as cur:
            cur.execute(
                "delete from news_info where id=%s or title in (%s, %s)",
                (news_id, title, edited_title),
            )
        db.close()
