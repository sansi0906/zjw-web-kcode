# -*- coding: utf-8 -*-
from __future__ import annotations

from config.settings import ENV_CHOICES, ENV_URLS, settings


def test_env_urls_cover_all_choices() -> None:
    assert set(ENV_CHOICES) <= set(ENV_URLS)
    for url in ENV_URLS.values():
        assert url.startswith("http")


def test_current_environment_is_resolved() -> None:
    assert settings.env_name in ENV_CHOICES
    assert settings.base_url.startswith("http")
    assert settings.base_url.endswith("/")


def test_viewport_is_positive() -> None:
    assert settings.viewport_width > 0
    assert settings.viewport_height > 0
