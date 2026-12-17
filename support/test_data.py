# -*- coding: utf-8 -*-
"""集中式测试数据加载与结构校验。"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
DATA_FILE = ROOT / "data" / "test_data.yaml"
SCHEMA_VERSION = 1
REQUIRED_TOP_LEVEL = ("navigation", "font_tests", "ui_quality")


def load_test_data(path: Path | str | None = None) -> dict[str, Any]:
    """读取并校验 data/test_data.yaml。

    只做结构校验，不把站点文案写死在 Python 里；内容变更仍由 YAML 驱动。
    """
    file = Path(path) if path else DATA_FILE
    if not file.exists():
        raise FileNotFoundError(f"测试数据文件不存在: {file}")

    data = yaml.safe_load(file.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("test_data.yaml 顶层必须是对象")

    version = data.get("schema_version")
    if version != SCHEMA_VERSION:
        raise ValueError(f"schema_version 应为 {SCHEMA_VERSION}，实际为 {version!r}")

    missing = [key for key in REQUIRED_TOP_LEVEL if key not in data]
    if missing:
        raise ValueError(f"test_data.yaml 缺少顶层字段: {', '.join(missing)}")

    for key in ("navigation", "font_tests", "ui_quality"):
        if not isinstance(data[key], dict):
            raise ValueError(f"test_data.yaml.{key} 必须是对象")

    return data
