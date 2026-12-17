# -*- coding: utf-8 -*-
from __future__ import annotations

from support.data_factory import DataFactory


def test_text_is_unique_and_traceable() -> None:
    factory = DataFactory(run_id="12010000")
    first = factory.text("自动化测试", "求购")
    second = factory.text("自动化测试", "求购")
    assert first == "自动化测试-求购-12010000-001"
    assert second == "自动化测试-求购-12010000-002"
    assert first != second


def test_inquiry_returns_modal_field_order() -> None:
    factory = DataFactory(run_id="12010000")
    values = factory.inquiry(product="钢材")
    assert len(values) == 4
    assert values[0].startswith("自动化测试-钢材-求购-12010000")
    assert values[1] == "测试联系人"
    assert values[2] == "13800000000"
    assert values[3] == "自动化测试企业"


def test_attach_writes_all_created_values() -> None:
    factory = DataFactory(run_id="12010000")
    factory.text("自动化测试", "通知")

    class FakeAllure:
        attachment_type = type("AttachmentType", (), {"TEXT": "text"})()

        def __init__(self) -> None:
            self.calls: list[tuple[str, str, str]] = []

        def attach(self, body: str, name: str, attachment_type: str) -> None:
            self.calls.append((body, name, attachment_type))

    fake = FakeAllure()
    factory.attach(fake)
    assert fake.calls
    body, name, kind = fake.calls[0]
    assert "12010000" in body
    assert name == "测试数据"
    assert kind == "text"
