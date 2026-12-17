# -*- coding: utf-8 -*-
"""兼容入口：文档和历史代码中常用的 `pages.base_page`。

真正的实现放在 `pages/base.py`，这里只做再导出，避免两套基类。
"""
from pages.base import BaseComponent, BasePage, PageContext

__all__ = ["BaseComponent", "BasePage", "PageContext"]
