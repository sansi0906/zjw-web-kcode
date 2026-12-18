# -*- coding: utf-8 -*-
from __future__ import annotations

from support.report_html import TestReportGenerator as ReportGenerator
from support.skip_reason import classify_skip


def test_classify_skip_prefers_bug_id_label() -> None:
    assert classify_skip({"message": "whatever"}, {"bug_id": "BUG-024"}) == "xfail"


def test_classify_skip_falls_back_to_xfail_message() -> None:
    assert classify_skip({"message": "XFAIL BUG-024 注册页"}) == "xfail"


def test_classify_skip_other_skip_is_precondition() -> None:
    assert classify_skip({"message": "Skip: 未配置 TEST_ACCOUNT"}) == "precondition"


def test_report_html_classifies_skipped_by_bug_id_label(tmp_path) -> None:
    generator = ReportGenerator(str(tmp_path))
    generator._process_test_result(
        {
            "status": "skipped",
            "labels": [
                {"name": "feature", "value": "注册"},
                {"name": "bug_id", "value": "BUG-024"},
            ],
            "statusDetails": {"message": "BUG-024 注册页存在两个同名企业信息分组"},
            "start": 1000,
            "stop": 1200,
        }
    )

    assert generator.summary["skipped"] == 1
    assert generator.summary["xfail"] == 1
    assert generator.summary["precondition_skip"] == 0
    assert generator.test_results[0]["skip_kind"] == "xfail"
    assert generator.test_results[0]["bug_id"] == "BUG-024"


def test_report_html_keeps_plain_skip_as_precondition(tmp_path) -> None:
    generator = ReportGenerator(str(tmp_path))
    generator._process_test_result(
        {
            "status": "skipped",
            "labels": [{"name": "feature", "value": "首页"}],
            "statusDetails": {"message": "Skip: 未配置 TEST_ACCOUNT"},
            "start": 1000,
            "stop": 1100,
        }
    )

    assert generator.summary["precondition_skip"] == 1
    assert generator.test_results[0]["skip_kind"] == "precondition"
