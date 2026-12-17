# -*- coding: utf-8 -*-
"""登录弹窗封装（PC / H5）。

登录是绝大多数用例的前置条件，不是被测页面本身，所以放在 support/，
不放进 pages/components/。这里只收敛三件事：

1. 入口定位：PC 用右侧登录卡按钮；H5 只在顶部 48px 区域找可见的「登录」叶子节点，
   不再用 `body *:text-is('登录')` 这种全页扫描；
2. 弹窗范围：所有输入、同意勾选、提交都限定在登录弹窗根节点内，避免命中页面其他
   `.n-checkbox` / `button:has-text('登录')`；
3. 等待口径：入口可见、弹窗可见、账号框可见、同意勾选生效，全部用可观察条件。
"""
from __future__ import annotations

import re

from playwright.sync_api import Locator, Page, expect

DEFAULT_ACCOUNT_PLACEHOLDER = "请输入账号"
DEFAULT_CODE_PLACEHOLDER = "请输入验证码"
DEFAULT_CONSENT_TEXT = "我已阅读并同意"
DEFAULT_SUBMIT_TEXT = "登录"


class LoginModal:
    """PC/H5 共用的登录弹窗操作器。"""

    def __init__(
        self,
        page: Page,
        *,
        account_placeholder: str = DEFAULT_ACCOUNT_PLACEHOLDER,
        code_placeholder: str = DEFAULT_CODE_PLACEHOLDER,
        consent_text: str = DEFAULT_CONSENT_TEXT,
        submit_text: str = DEFAULT_SUBMIT_TEXT,
    ) -> None:
        self.page = page
        self.account_placeholder = account_placeholder
        self.code_placeholder = code_placeholder
        self.consent_text = consent_text
        self.submit_text = submit_text

    # ==================== 定位 ====================

    @property
    def root(self) -> Locator:
        """登录弹窗根节点，用账号输入框反查，避免命中询价等其他 .n-modal。"""
        return self.page.locator(
            f".n-modal:has(input[placeholder='{self.account_placeholder}'])"
        ).first

    @property
    def account_input(self) -> Locator:
        return self.root.locator(f"input[placeholder='{self.account_placeholder}']").first

    @property
    def code_input(self) -> Locator:
        return self.root.locator(f"input[placeholder='{self.code_placeholder}']").first

    def is_open(self) -> bool:
        return self.root.count() > 0 and self.root.is_visible()

    def wait_ready(self, timeout_ms: int = 15000) -> "LoginModal":
        self.root.wait_for(state="visible", timeout=timeout_ms)
        self.account_input.wait_for(state="visible", timeout=timeout_ms)
        return self

    # ==================== 入口 ====================

    def open_pc(
        self,
        *,
        trigger_selector: str = ".user-card-actions button",
        timeout_ms: int = 15000,
    ) -> "LoginModal":
        self.page.locator(trigger_selector).first.click()
        return self.wait_ready(timeout_ms)

    def h5_entry(self) -> Locator:
        """H5 顶部登录入口：必须是可见、有尺寸、位于首屏 60px 内的「登录」叶子节点。"""
        candidates = self.page.get_by_text("登录", exact=True)
        fallback: Locator | None = None
        for index in range(candidates.count()):
            loc = candidates.nth(index)
            try:
                if not loc.is_visible():
                    continue
                box = loc.bounding_box()
                if not box or box["width"] <= 0 or box["height"] <= 0:
                    continue
                fallback = loc
                if box["y"] < 60:
                    return loc
            except Exception:
                continue
        if fallback is not None:
            return fallback
        raise AssertionError("H5 顶部未找到可见的「登录」入口")

    def wait_for_h5_entry(self, timeout_ms: int = 10000) -> Locator:
        entry = self.h5_entry()
        entry.wait_for(state="visible", timeout=timeout_ms)
        return entry

    def open_h5(self, *, timeout_ms: int = 15000) -> "LoginModal":
        self.wait_for_h5_entry(timeout_ms).click()
        return self.wait_ready(timeout_ms)

    # ==================== 表单 ====================

    def fill(self, account: str, code: str) -> "LoginModal":
        self.account_input.fill(account)
        self.code_input.fill(code)
        return self

    def accept_consent(self) -> "LoginModal":
        consent = self.root.locator(".n-checkbox").filter(has_text=self.consent_text).first
        consent.wait_for(state="visible", timeout=5000)
        if self._consent_checked(consent):
            return self

        # Naive UI 的点击热区在 .n-checkbox-box，直接点根节点在部分弹窗里不会触发切换。
        box = consent.locator(".n-checkbox-box").first
        for _ in range(3):
            box.click()
            try:
                expect(consent).to_have_class(
                    re.compile("n-checkbox--checked"), timeout=3000
                )
                return self
            except AssertionError:
                continue
        raise AssertionError(f"「{self.consent_text}」勾选未生效")

    @staticmethod
    def _consent_checked(consent: Locator) -> bool:
        cls = consent.get_attribute("class") or ""
        return "n-checkbox--checked" in cls or consent.get_attribute("aria-checked") == "true"

    def submit(self) -> "LoginModal":
        button = self.root.get_by_role("button", name=self.submit_text, exact=True)
        if button.count() == 0:
            button = self.root.locator("button").filter(has_text=self.submit_text)
        button.last.click()
        return self
