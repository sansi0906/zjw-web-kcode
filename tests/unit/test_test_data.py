# -*- coding: utf-8 -*-
from __future__ import annotations

import json

import pytest

from support.atomic_io import atomic_write_json
from support.test_data import DATA_FILE, load_test_data


def test_load_test_data_has_required_sections() -> None:
    data = load_test_data()
    assert data["schema_version"] == 1
    assert "navigation" in data
    assert "font_tests" in data
    assert "ui_quality" in data
    assert "environments" not in data, "环境 URL 只允许在 config/settings.py 定义"


def test_load_test_data_rejects_bad_schema(tmp_path) -> None:
    bad = tmp_path / "bad.yaml"
    bad.write_text("schema_version: 2\nnavigation: {}\nfont_tests: {}\nui_quality: {}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="schema_version"):
        load_test_data(bad)


def test_atomic_write_json_leaves_complete_file(tmp_path) -> None:
    target = tmp_path / "state.json"
    atomic_write_json(target, {"cookies": [1, 2], "origins": []})
    assert json.loads(target.read_text(encoding="utf-8")) == {"cookies": [1, 2], "origins": []}
    assert not list(tmp_path.glob("*.tmp"))


def test_data_file_exists() -> None:
    assert DATA_FILE.exists()
