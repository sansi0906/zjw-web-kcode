"""全局装配层：只负责注册 fixtures 与 hooks，具体实现见 tests/fixtures/、tests/hooks.py。"""
from __future__ import annotations

import os
import sys

import pytest
import requests

from config.settings import settings

# 统一 UTF-8 输出，减少 Windows 终端乱码
os.environ.setdefault("PYTHONIOENCODING", "utf-8")
for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


@pytest.fixture(autouse=True)
def _readonly_api_guard(monkeypatch: pytest.MonkeyPatch):
    """只读模式下在 requests 层兜底：任何非 GET/HEAD/OPTIONS 都直接失败。"""
    if not settings.readonly:
        return
    original = requests.Session.request

    def guarded(self, method, url, *args, **kwargs):
        if str(method).upper() not in ("GET", "HEAD", "OPTIONS"):
            raise AssertionError(f"只读模式禁止 {method} {url}")
        return original(self, method, url, *args, **kwargs)

    monkeypatch.setattr(requests.Session, "request", guarded)

from tests.fixtures.auth import (  # noqa: E402,F401
    admin_page,
    association_page,
    auth_state_h5,
    auth_state_pc,
    enterprise_page,
    gov_page,
    h5_logged_in_page,
    logged_in_page,
    operator_page,
    role_auth_state,
)
from tests.fixtures.browser import (  # noqa: E402,F401
    browser,
    console_errors,
    desktop_page,
    h5_page,
    page,
)
from tests.fixtures.data import factory  # noqa: E402,F401
from tests.fixtures.faults import faults  # noqa: E402,F401
from tests.fixtures.truth import truth  # noqa: E402,F401
from tests.hooks import (  # noqa: E402,F401
    pytest_addoption,
    pytest_collection_modifyitems,
    pytest_configure,
    pytest_runtest_makereport,
    pytest_runtest_setup,
    pytest_terminal_summary,
)
