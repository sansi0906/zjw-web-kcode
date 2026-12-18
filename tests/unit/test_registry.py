# -*- coding: utf-8 -*-
from __future__ import annotations

import pytest

from support import registry


def test_home_registry_reads_nav_and_routes() -> None:
    texts = registry.nav_texts("home_web")
    assert texts[0] == "首页"
    assert "供应大厅" in texts
    assert registry.route("home", "home_web") == "/"
    assert registry.route("register", "home_web") == "/register"


def test_home_registry_reads_sections_and_floor_nav() -> None:
    assert registry.section("hero", "home_web")["title"] == "智建生态 链通未来"
    assert registry.floor_items("home_web")[0] == "供需对接"


def test_registry_missing_site_raises_file_not_found() -> None:
    with pytest.raises(FileNotFoundError, match="站点注册表不存在"):
        registry.load("__missing_site__")


def test_registry_missing_route_reports_site_and_path() -> None:
    with pytest.raises(registry.RegistryError, match="home_web 缺少 routes.__missing__"):
        registry.route("__missing__", "home_web")


def test_registry_missing_section_lists_site() -> None:
    with pytest.raises(registry.RegistryError, match="home_web 未注册版块"):
        registry.section("__missing__", "home_web")
