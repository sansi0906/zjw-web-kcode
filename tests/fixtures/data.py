# -*- coding: utf-8 -*-
"""测试数据 fixtures。"""
from __future__ import annotations

import pytest


@pytest.fixture(scope="session")
def factory():
    """测试数据工厂（唯一文案 + 造数记录），见 support/data_factory.py。"""
    from support.data_factory import DataFactory

    return DataFactory()
