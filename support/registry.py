"""页面结构注册表加载器：用例只读注册表，不硬编码文案与路由"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
SITE_DIR = ROOT / "data" / "site"


class RegistryError(RuntimeError):
    """站点 YAML 与访问器约定不一致；错误信息必须带站点名与字段路径。"""


@lru_cache(maxsize=8)
def load(name: str, reload: bool = False) -> dict:
    """加载 data/site/<name>.yaml"""
    path = SITE_DIR / f"{name}.yaml"
    if not path.exists():
        raise FileNotFoundError(f"站点注册表不存在: {path}")
    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f)
    if not isinstance(data, dict):
        raise RegistryError(f"站点注册表 {name} 顶层必须是对象，实际为 {type(data).__name__}")
    return data


def site(name: str = "home_web") -> dict:
    return load(name)


def _path(data: dict, path: str, name: str) -> Any:
    """按 a.b.c 读取嵌套键；缺失时抛带站点/字段的 RegistryError。"""
    current = data
    for key in path.split("."):
        if not isinstance(current, dict) or key not in current:
            raise RegistryError(f"站点注册表 {name} 缺少 {path}")
        current = current[key]
    return current


def nav_items(name: str = "home_web") -> list[dict]:
    nav = _path(site(name), "header.nav", name)
    if not isinstance(nav, list) or any(not isinstance(item, dict) for item in nav):
        raise RegistryError(f"站点注册表 {name} 的 header.nav 必须是对象列表")
    return nav


def nav_texts(name: str = "home_web") -> list[str]:
    texts = []
    for index, item in enumerate(nav_items(name)):
        text = item.get("text")
        if not isinstance(text, str):
            raise RegistryError(f"站点注册表 {name} 缺少 header.nav[{index}].text")
        texts.append(text)
    return texts


def route(key: str, name: str = "home_web") -> str:
    value = _path(site(name), f"routes.{key}", name)
    if not isinstance(value, str):
        raise RegistryError(f"站点注册表 {name} 的 routes.{key} 必须是字符串")
    return value


def section(key: str, name: str = "home_web") -> dict:
    sections = _path(site(name), "sections", name)
    if not isinstance(sections, list):
        raise RegistryError(f"站点注册表 {name} 的 sections 必须是列表")
    for s in sections:
        if isinstance(s, dict) and s.get("key") == key:
            return s
    raise RegistryError(f"站点注册表 {name} 未注册版块: {key}")


def floor_items(name: str = "home_web") -> list[str]:
    items = _path(site(name), "floor_nav.items", name)
    if not isinstance(items, list) or any(not isinstance(item, str) for item in items):
        raise RegistryError(f"站点注册表 {name} 的 floor_nav.items 必须是字符串列表")
    return items


def known_issue(case_id: str, name: str = "home_web") -> dict | None:
    for issue in site(name).get("known_issues", []):
        if case_id in issue.get("case", []):
            return issue
    return None
