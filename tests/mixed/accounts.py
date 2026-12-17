"""固定测试账号清单的单一事实来源。

所有用例、脚本和清理逻辑都从这里读取账号，不再各自硬编码手机号。
清单变更只改 ``test_accounts.json``，并用 ``python -m tests.mixed.ensure_accounts``
做幂等补齐、``python -m tests.mixed.verify_accounts`` 做校验。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable

CONFIG_PATH = Path(__file__).resolve().parent / "test_accounts.json"
EXAMPLE_PATH = Path(__file__).resolve().parent / "test_accounts.example.json"


class ProtectedTestDataError(RuntimeError):
    """清理逻辑试图删除固定账号或其归属数据时抛出。"""


def load_config(path: Path | None = None) -> dict[str, Any]:
    target = path or (CONFIG_PATH if CONFIG_PATH.exists() else EXAMPLE_PATH)
    with open(target, "r", encoding="utf-8") as fh:
        return json.load(fh)


CONFIG = load_config()
ACCOUNTS: dict[str, dict[str, Any]] = CONFIG.get("accounts", {})
ENTITIES: dict[str, dict[str, Any]] = CONFIG.get("entities", {})
LOGIN_CODE: str = CONFIG.get("login_code", "000000")

# 角色顺序固定，避免每次登录/校验产出随机顺序
ROLE_KEYS = ("super_admin", "platform_operator", "association_admin", "enterprise_admin", "government")
ROLE_ACCOUNTS = {key: ACCOUNTS[key] for key in ROLE_KEYS if key in ACCOUNTS}

PROTECTED_MOBILES = frozenset(acc["mobile"] for acc in ACCOUNTS.values() if acc.get("mobile"))
PROTECTED_USER_IDS = frozenset(acc["user_id"] for acc in ACCOUNTS.values() if acc.get("user_id"))
PROTECTED_ASSOCIATION_IDS = (
    frozenset({ENTITIES["association"]["id"]}) if "association" in ENTITIES else frozenset()
)
PROTECTED_ENTERPRISE_IDS = (
    frozenset({ENTITIES["enterprise"]["id"]}) if "enterprise" in ENTITIES else frozenset()
)


def account(key: str) -> dict[str, Any]:
    return ACCOUNTS[key]


def mobile_of(key: str) -> str:
    return ACCOUNTS[key]["mobile"]


def is_protected_user(*, user_id: int | None = None, mobile: str | None = None) -> bool:
    return (user_id is not None and user_id in PROTECTED_USER_IDS) or (
        mobile is not None and mobile in PROTECTED_MOBILES
    )


def guard_cleanup(
    *,
    enterprise_ids: Iterable[int] = (),
    ass_ids: Iterable[int] = (),
    user_ids: Iterable[int] = (),
) -> None:
    """在删除前拦截固定账号及其归属组织，防止误删导致账号失效。"""
    bad_enterprise = sorted(set(enterprise_ids) & PROTECTED_ENTERPRISE_IDS)
    bad_ass = sorted(set(ass_ids) & PROTECTED_ASSOCIATION_IDS)
    bad_user = sorted(set(user_ids) & PROTECTED_USER_IDS)
    if bad_enterprise or bad_ass or bad_user:
        raise ProtectedTestDataError(
            "拒绝删除固定测试数据："
            f"企业={bad_enterprise} 协会={bad_ass} 用户={bad_user}"
        )


__all__ = [
    "ACCOUNTS",
    "CONFIG",
    "CONFIG_PATH",
    "ENTITIES",
    "LOGIN_CODE",
    "PROTECTED_ASSOCIATION_IDS",
    "PROTECTED_ENTERPRISE_IDS",
    "PROTECTED_MOBILES",
    "PROTECTED_USER_IDS",
    "ProtectedTestDataError",
    "ROLE_ACCOUNTS",
    "ROLE_KEYS",
    "account",
    "guard_cleanup",
    "is_protected_user",
    "load_config",
    "mobile_of",
]
