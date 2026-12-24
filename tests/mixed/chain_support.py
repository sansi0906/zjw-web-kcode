"""协会需求混合链路试验的公共支撑：真实接口 + 真实数据库 + 可回滚测试数据。

设计目标：
1. 一次链路里同时拿到 UI、接口响应、数据库落库结果，失败能定位到具体层。
2. 所有测试数据自创自清，不碰现有 92 家企业 / 13 家协会。
3. 配置只用环境变量覆盖，默认值就是当前测试环境，便于后续复跑。
"""
from __future__ import annotations

import json
import os
import random
import time
from pathlib import Path
from typing import Any

import psycopg2
import requests

from tests.mixed.accounts import guard_cleanup
from config.settings import settings

API_BASE = settings.api_base.rstrip("/")
DB_CONFIG = {
    "host": settings.db_host,
    "port": settings.db_port,
    "dbname": settings.db_name,
    "user": settings.db_user,
    "password": settings.db_password,
    "connect_timeout": 8,
}
ADMIN_MOBILE = os.getenv("TEST_ADMIN_MOBILE", settings.account_super_admin)
TEST_MOBILE_PREFIX = "1741388"


def new_test_mobile() -> str:
    """仅生成 17413-17489 未分配段中的测试号，避免命中真实用户；禁止再生成 199 等公众号段。"""
    return f"{TEST_MOBILE_PREFIX}{random.randint(1000, 9999):04d}"

LOGIN_CODE = os.getenv("TEST_LOGIN_CODE", "000000")


def connect_db():
    conn = psycopg2.connect(**DB_CONFIG)
    conn.autocommit = True
    return conn


class ChainApi:
    """轻量接口客户端，保留原始响应便于 Allure 取证。"""

    def __init__(self) -> None:
        self.session = requests.Session()
        self.session.trust_env = False

    def login(self, mobile: str = ADMIN_MOBILE, code: str = LOGIN_CODE) -> str:
        resp = self.session.post(
            f"{API_BASE}/sys/auth/mobile/login",
            json={"mobile": mobile, "code": code},
            timeout=30,
        )
        body = self._json(resp)
        _assert_business_ok(body, "登录")
        token = (body.get("data") or {}).get("access_token")
        assert token, f"登录未返回 access_token: {body}"
        return token

    def call(
        self,
        method: str,
        path: str,
        token: str | None = None,
        *,
        json_body: Any | None = None,
        params: dict | None = None,
        files: dict | None = None,
        data: dict | None = None,
        extra_headers: dict | None = None,
    ) -> tuple[requests.Response, dict]:
        method = method.upper()
        if settings.readonly and method not in ("GET", "HEAD", "OPTIONS"):
            raise AssertionError(f"只读模式禁止 {method} {API_BASE}{path}")
        headers = {"Authorization": token} if token else {}
        if extra_headers:
            headers.update(extra_headers)
        resp = self.session.request(
            method,
            f"{API_BASE}{path}",
            headers=headers,
            json=json_body,
            params=params,
            files=files,
            data=data,
            timeout=60,
        )
        return resp, self._json(resp)

    @staticmethod
    def _json(resp: requests.Response) -> dict:
        try:
            return resp.json()
        except ValueError:
            return {"_raw": resp.text[:2000], "_status": resp.status_code}


def _assert_business_ok(body: dict, action: str) -> None:
    assert str(body.get("code")) in ("0", "200"), f"{action}失败: {body}"


def business_ok(body: dict) -> bool:
    return str(body.get("code")) in ("0", "200")


def db_scalar(conn, sql: str, params: tuple = ()) -> Any:
    with conn.cursor() as cur:
        cur.execute(sql, params)
        row = cur.fetchone()
    return row[0] if row else None


def db_row(conn, sql: str, params: tuple = ()) -> dict | None:
    with conn.cursor() as cur:
        cur.execute(sql, params)
        cols = [d[0] for d in cur.description]
        row = cur.fetchone()
    return dict(zip(cols, row)) if row else None


def new_id() -> int:
    """测试数据 ID：时间戳毫秒 + 进程内自增序号，避免同毫秒内企业/用户 ID 撞车。"""
    global _ID_SEQ
    _ID_SEQ += 1
    return int(time.time() * 1000) * 10000 + (_ID_SEQ % 10000) * 10 + random.randint(0, 9)


_ID_SEQ = 0


def create_temp_enterprise(conn, tag: str) -> dict:
    """克隆一条真实企业数据，改成独立测试企业；不创建账号、不影响原企业。"""
    template = db_row(
        conn,
        """
        select id, industry_id from enterprise_info
        where review_status = 'review_pass' and status = 1 and deleted = 0
          and industry_id is not null and overview is not null
        order by id limit 1
        """,
    )
    assert template, "找不到可用于克隆的已审核企业模板"
    eid = new_id()
    suffix = f"{int(time.time() * 1000) % 100000000:08d}{random.randint(10, 99)}"
    name = f"混合链路试验企业{tag}{suffix}"[:255]
    credit = f"MIX{suffix}{random.randint(100, 999)}"[:255]
    phone = new_test_mobile()
    with conn.cursor() as cur:
        cur.execute(
            """
            insert into enterprise_info (
                id, business_license, logo, name, credit_code,
                registered_capital, registered_type, registered_date, registered_address,
                business_scope, contact_name, contact_phone, contact_email,
                product_and_service, employee_size, annual_output_value,
                status, review_status, professional_id, postal_address, review_remark,
                org_id, deleted, creator, create_time, updater, update_time,
                industry_id, province, city, district, competence, overview, honor
            )
            select
                %s, business_license, logo, %s, %s,
                registered_capital, registered_type, registered_date, registered_address,
                business_scope, '自动化', %s, contact_email,
                product_and_service, employee_size, annual_output_value,
                1, 'review_pass', professional_id, postal_address, '',
                0, 0, creator, now(), updater, now(),
                industry_id, province, city, district, competence, 'INIT-OVERVIEW', 'INIT-HONOR'
            from enterprise_info where id = %s
            """,
            (eid, name, credit, phone, template["id"]),
        )
    return {
        "id": eid,
        "name": name,
        "credit_code": credit,
        "contact_phone": phone,
        "industry_id": template["industry_id"],
    }


def create_temp_association(conn, tag: str) -> dict:
    aid = new_id()
    name = f"混合链路试验协会{tag}{int(time.time() * 1000) % 1000000:06d}"[:128]
    with conn.cursor() as cur:
        cur.execute(
            """
            insert into industry_association (
                id, name, contact_name, contact_phone, review_status, review_remark,
                org_id, deleted, creator, create_time, updater, update_time, logo
            ) values (%s, %s, '自动化', '17400000000', 'review_pass', '', 0, 0, 0, now(), 0, now(), null)
            """,
            (aid, name),
        )
    return {"id": aid, "name": name}


def create_member_ref(conn, enterprise_id: int, ass_id: int, member_type: str, review_status: str = "review_pass") -> int:
    rid = new_id()
    with conn.cursor() as cur:
        cur.execute(
            """
            insert into enterprise_association_ref (
                id, enterprise_id, ass_id, review_status, review_remark,
                org_id, deleted, creator, create_time, updater, update_time, member_type
            ) values (%s, %s, %s, %s, '', 0, 0, 0, now(), 0, now(), %s)
            """,
            (rid, enterprise_id, ass_id, review_status, member_type),
        )
    return rid


def cleanup(conn, enterprise_ids: list[int] | None = None, ass_ids: list[int] | None = None) -> None:
    enterprise_ids = enterprise_ids or []
    ass_ids = ass_ids or []
    # 固定账号归属的企业/协会禁止删除，避免把测试账号的登录上下文清掉
    guard_cleanup(enterprise_ids=enterprise_ids, ass_ids=ass_ids)
    with conn.cursor() as cur:
        if enterprise_ids:
            cur.execute(
                "delete from enterprise_association_ref where enterprise_id = any(%s)",
                (enterprise_ids,),
            )
            cur.execute("delete from enterprise_info where id = any(%s)", (enterprise_ids,))
        if ass_ids:
            cur.execute(
                "delete from enterprise_association_ref where ass_id = any(%s)",
                (ass_ids,),
            )
            cur.execute("delete from industry_association where id = any(%s)", (ass_ids,))


def create_association_with_user(api: ChainApi, operator_token: str, conn, tag: str) -> dict:
    """通过真实后台接口创建协会，连带生成 type=2 协会账号；用于角色链路。"""
    phone = new_test_mobile()
    name = f"混合链路试验协会{tag}{int(time.time() * 1000) % 1000000:06d}"[:128]
    resp, body = api.call(
        "POST",
        "/association",
        token=operator_token,
        json_body={"name": name, "contactName": "自动化", "contactPhone": phone},
    )
    assert resp.status_code == 200, f"创建协会 HTTP {resp.status_code}: {resp.text[:300]}"
    assert business_ok(body), f"创建协会失败: {body}"
    row = db_row(
        conn,
        "select id, name, contact_name, contact_phone, review_status from industry_association where name=%s",
        (name,),
    )
    assert row, f"创建协会后数据库查不到 {name}"
    token = api.login(phone)
    return {**row, "phone": phone, "token": token}


def cleanup_association_with_user(conn, ass: dict) -> None:
    guard_cleanup(ass_ids=[ass["id"]])
    with conn.cursor() as cur:
        cur.execute("delete from enterprise_association_ref where ass_id=%s", (ass["id"],))
        cur.execute("select id from sys_user where mobile=%s", (ass["phone"],))
        row = cur.fetchone()
        if row:
            guard_cleanup(user_ids=[int(row[0])])
            cur.execute("delete from sys_user_role where user_id=%s", (row[0],))
            cur.execute("delete from sys_user where id=%s", (row[0],))
        cur.execute("delete from sys_org where id=%s", (ass["id"],))
        cur.execute("delete from industry_association where id=%s", (ass["id"],))


def create_enterprise_account(conn, enterprise: dict) -> int:
    """给临时企业补一个 type=0 企业账号，平台审核通过时 updateUserRole 才不会取空。"""
    uid = new_id()
    with conn.cursor() as cur:
        cur.execute(
            """
            insert into sys_org (id, pid, name, sort, deleted, creator, create_time)
            values (%s, 0, %s, 0, 0, 0, now())
            """,
            (enterprise["id"], enterprise["name"]),
        )
        cur.execute(
            """
            insert into sys_user (
                id, username, password, real_name, mobile, org_id, super_admin, status,
                deleted, creator, create_time, review_status, type
            ) values (%s, %s, null, '自动化', %s, %s, 0, 1, 0, 0, now(), 0, 0)
            """,
            (uid, enterprise["contact_phone"], enterprise["contact_phone"], enterprise["id"]),
        )
    return uid


def cleanup_enterprise_account(conn, enterprise: dict, user_id: int) -> None:
    guard_cleanup(enterprise_ids=[enterprise["id"]], user_ids=[user_id])
    with conn.cursor() as cur:
        cur.execute("delete from sys_user_role where user_id=%s", (user_id,))
        cur.execute("delete from sys_user where id=%s", (user_id,))
        cur.execute("delete from sys_org where id=%s", (enterprise["id"],))



def attach_json(name: str, payload: Any) -> None:
    import allure

    allure.attach(
        json.dumps(payload, ensure_ascii=False, indent=2, default=str),
        name=name,
        attachment_type=allure.attachment_type.JSON,
    )


def attach_text(name: str, text: str) -> None:
    import allure

    allure.attach(text, name=name, attachment_type=allure.attachment_type.TEXT)


def make_png(path: Path, size: int, noise: bool = True) -> Path:
    """生成指定像素的 PNG；noise=True 时文件体积大，用来卡 2MB 边界。"""
    from PIL import Image

    if noise:
        img = Image.effect_noise((size, size), 100).convert("RGB")
    else:
        img = Image.new("RGB", (size, size), (30, 120, 200))
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, format="PNG", optimize=False)
    return path
