# -*- coding: utf-8 -*-
"""登录态文件完整性守卫：半成品 storage_state 不能被复用。"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.fixtures.auth import _state_has_login_user

pytestmark = pytest.mark.aux


def _write_state(path: Path, local_storage: list[dict[str, str]]) -> Path:
    path.write_text(
        json.dumps(
            {
                "cookies": [],
                "origins": [
                    {"origin": "http://example.test", "localStorage": local_storage}
                ],
            }
        ),
        encoding="utf-8",
    )
    return path


def test_complete_pc_state_is_reusable(tmp_path: Path) -> None:
    state = _write_state(
        tmp_path / "complete.json",
        [
            {"name": "maToken", "value": '"token"'},
            {"name": "user", "value": '"{}"'},
            {"name": "type", "value": "1"},
        ],
    )
    assert _state_has_login_user(state) is True


def test_token_only_state_is_rejected(tmp_path: Path) -> None:
    state = _write_state(
        tmp_path / "token-only.json",
        [{"name": "maToken", "value": '"token"'}],
    )
    assert _state_has_login_user(state) is False


def test_broken_state_is_rejected(tmp_path: Path) -> None:
    state = tmp_path / "broken.json"
    state.write_text("{not-json", encoding="utf-8")
    assert _state_has_login_user(state) is False
