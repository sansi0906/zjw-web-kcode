# -*- coding: utf-8 -*-
from __future__ import annotations

from support.urls import absolute_url


def test_absolute_url_normalizes_base_and_path() -> None:
    assert absolute_url("/supplyHall", base_url="http://127.0.0.1:3200/") == (
        "http://127.0.0.1:3200/supplyHall"
    )
    assert absolute_url("supplyHall", base_url="http://127.0.0.1:3200") == (
        "http://127.0.0.1:3200/supplyHall"
    )
    assert absolute_url("register", base_url="http://127.0.0.1:3200/app") == (
        "http://127.0.0.1:3200/app/register"
    )


def test_absolute_url_keeps_absolute_url() -> None:
    assert absolute_url("https://example.com/path?q=1") == "https://example.com/path?q=1"
