"""全局装配层：只负责注册 fixtures 与 hooks，具体实现见 tests/fixtures/、tests/hooks.py。"""
from __future__ import annotations

import os
import sys

# 统一 UTF-8 输出，减少 Windows 终端乱码
os.environ.setdefault("PYTHONIOENCODING", "utf-8")
for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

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
