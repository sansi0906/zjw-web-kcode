"""页面结构注册表加载器：用例只读注册表，不硬编码文案与路由"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
SITE_DIR = ROOT / "data" / "site"


@lru_cache(maxsize=8)
def load(name: str, reload: bool = False) -> dict:
    """加载 data/site/<name>.yaml"""
    path = SITE_DIR / f"{name}.yaml"
    if not path.exists():
        raise FileNotFoundError(f"站点注册表不存在: {path}")
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def site(name: str = "home_web") -> dict:
    return load(name)


def nav_items(name: str = "home_web") -> list[dict]:
    return site(name)["header"]["nav"]


def nav_texts(name: str = "home_web") -> list[str]:
    return [i["text"] for i in nav_items(name)]


def route(key: str, name: str = "home_web") -> str:
    return site(name)["routes"][key]


def section(key: str, name: str = "home_web") -> dict:
    for s in site(name)["sections"]:
        if s["key"] == key:
            return s
    raise KeyError(f"未注册的版块: {key}")


def floor_items(name: str = "home_web") -> list[str]:
    return site(name)["floor_nav"]["items"]


def known_issue(case_id: str, name: str = "home_web") -> dict | None:
    for issue in site(name).get("known_issues", []):
        if case_id in issue.get("case", []):
            return issue
    return None
