# -*- coding: utf-8 -*-
"""已废弃的兼容入口：请改用 `pages.base`。

真正的实现放在 `pages/base.py`，这里只做再导出，避免两套基类。
保留该模块是为了不破坏仓库外部的旧 import；仓库内部已无引用。
"""
import warnings

from pages.base import BaseComponent, BasePage, PageContext

warnings.warn(
    "pages.base_page 已废弃，请改用 pages.base",
    DeprecationWarning,
    stacklevel=2,
)

__all__ = ["BaseComponent", "BasePage", "PageContext"]
