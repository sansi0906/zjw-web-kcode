"""
登录动作封装（PC 端）

实测流程（2026-12-07）：
1. 未登录时首页右侧 .user-card 内点「立即登录」→ 弹 n-modal 登录框（不跳路由）；
2. 两个输入框：请输入账号 / 请输入验证码；验证码在测试环境固定 000000，不必点「发送验证码」；
3. 必须勾选「我已阅读并同意」——不勾选点登录无任何提示，弹窗原地不动；
4. 勾选后点「登录」，弹窗关闭，.user-card 变为 姓名 + 欢迎语 + 退出登录/进入后台；
5. 登录态写 localStorage：user（含 realName/orgName/type）、maToken、type。

登录是前置条件而非页面对象，所以放在 support/ 而不是 pages/components/。
"""
from __future__ import annotations

from playwright.sync_api import Error as PWError, Page

from config.settings import settings
from support import registry
from support.login_modal import LoginModal

DEFAULT_ACCOUNT = settings.test_account
DEFAULT_CODE = "000000"

# 角色账号只从本地 .env 读取，仓库与代码里不保留真实号码。
ROLE_ACCOUNTS = {
    "operator": (settings.account_operator or settings.test_account, "运营"),
    "association": (settings.account_association, "协会"),
    "enterprise": (settings.account_enterprise, "企业"),
    "admin": (settings.account_super_admin, "超级管理员"),
    "gov": (settings.account_gov, "政府"),
}


def _require_account(account: str, role: str = "") -> str:
    if not account:
        label = f"（{role}）" if role else ""
        raise RuntimeError(
            f"未配置登录账号{label}：请在本地 .env 设置 TEST_ACCOUNT / TEST_ACCOUNT_<ROLE>"
        )
    return account


def role_account(role: str) -> str:
    """按角色取账号；未知角色抛错，避免静默用错账号。"""
    if role not in ROLE_ACCOUNTS:
        raise KeyError(f"未知角色 {role}，可选：{list(ROLE_ACCOUNTS)}")
    return _require_account(ROLE_ACCOUNTS[role][0], role)


def login(
    page: Page,
    account: str = DEFAULT_ACCOUNT,
    code: str = DEFAULT_CODE,
    site: str = "home_web",
    timeout_ms: int = 15000,
) -> None:
    """在首页完成登录；已登录则直接返回。失败抛 AssertionError。"""
    account = _require_account(account)
    cfg = registry.site(site)["login"]
    if is_logged_in(page):
        return

    card = page.locator(".user-card").first
    card.wait_for(state="visible", timeout=timeout_ms)

    modal = LoginModal(
        page,
        account_placeholder=cfg["inputs"]["account"],
        code_placeholder=cfg["inputs"]["code"],
        consent_text=cfg["consent"],
        submit_text=cfg["submit"],
    )
    modal.open_pc(
        trigger_selector=cfg.get("trigger", ".user-card-actions button"),
        timeout_ms=timeout_ms,
    )
    modal.fill(account, code).accept_consent().submit()

    if not _wait_logged_in(page, timeout_ms):
        still_open = modal.is_open()
        raise AssertionError(
            f"登录失败（弹窗仍打开={still_open}）：账号 {account}，请确认验证码与「我已阅读并同意」勾选"
        )


def _wait_logged_in(page: Page, timeout_ms: int) -> bool:
    """等待 .user-card 出现「退出登录」；超时返回 False 由调用方给出业务错误。"""
    try:
        page.wait_for_function(
            """() => {
                const card = document.querySelector('.user-card');
                if (!card) return false;
                const txt = card.innerText || '';
                return txt.includes('退出登录') && !txt.includes('立即登录');
            }""",
            timeout=timeout_ms,
        )
        return True
    except Exception:
        return False


def is_logged_in(page: Page) -> bool:
    """右侧登录卡出现「退出登录」且不再有「立即登录」即为已登录"""
    return page.evaluate(
        """() => {
            const card = document.querySelector('.user-card');
            if (!card) return false;
            const txt = (card.innerText || '');
            return txt.includes('退出登录') && !txt.includes('立即登录');
        }"""
    )


def login_h5(page: Page, account: str = DEFAULT_ACCOUNT, code: str = DEFAULT_CODE,
             timeout_ms: int = 15000) -> None:
    """H5 首页登录：顶部「登录」→ 弹窗 → 账号/验证码 → 同意 → 提交。

    H5 没有 PC 的 .user-card，所以成败以 localStorage.maToken 是否落库判断。
    """
    account = _require_account(account)
    if page.evaluate("() => !!localStorage.getItem('maToken')"):
        return

    modal = LoginModal(page)
    modal.open_h5(timeout_ms=timeout_ms)
    modal.fill(account, code).accept_consent().submit()

    try:
        page.wait_for_function("() => !!localStorage.getItem('maToken')", timeout=timeout_ms)
    except Exception as exc:
        raise AssertionError("H5 登录失败：localStorage 未写入 maToken") from exc


def user_profile(page: Page) -> dict:
    """读 localStorage.user（已登录时）

    实测该值可能是「JSON 字符串里再套一层 JSON」，所以循环解析到 dict 为止。
    """
    import json

    raw = None
    for attempt in range(3):
        try:
            raw = page.evaluate("""() => localStorage.getItem('user')""")
            break
        except PWError:
            # 登录成功后 SPA 可能立刻刷新一次，evaluate 会因执行上下文销毁失败；
            # 等新文档加载完成再读，最多重试 3 次。
            if attempt == 2:
                raise
            page.wait_for_load_state("domcontentloaded", timeout=10000)
    data = raw
    for _ in range(3):
        if not isinstance(data, str):
            break
        try:
            data = json.loads(data)
        except ValueError:
            return {}
    return data if isinstance(data, dict) else {}
