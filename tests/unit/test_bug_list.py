# -*- coding: utf-8 -*-
from __future__ import annotations

from pathlib import Path

from support.bug_list import _classify_skip, generate_route_matrix


def test_route_matrix_reads_site_yaml(tmp_path: Path) -> None:
    out = Path(generate_route_matrix(str(tmp_path)))
    text = out.read_text(encoding="utf-8")

    assert "| home_web | PC | `/` |" in text
    assert "| home_h5 | H5 | `/` |" in text
    assert "| price_info_web | PC | `/priceInfo` |" in text
    assert "| achievement_web | PC | `/achievementTransformation` |" in text
    assert "成果转化入口已下线" in text
    assert "| boards |" not in text


def test_route_matrix_is_not_empty(tmp_path: Path) -> None:
    out = Path(generate_route_matrix(str(tmp_path)))
    lines = [line for line in out.read_text(encoding="utf-8").splitlines() if line.startswith("| ")]
    assert len(lines) >= 10, f"路由矩阵行数异常：{len(lines)}"


def test_classify_xfail_message() -> None:
    # Allure 会在 xfail 的 statusDetails.message 前加 XFAIL，不能只看 pytest 原始 reason。
    assert _classify_skip({"message": "XFAIL BUG-024 注册页存在两个同名企业信息分组"}) == "xfail"


def test_classify_xfail_by_bug_id_label() -> None:
    # 新结果带 bug_id 标签，不依赖 message 前缀，避免 Allure 版本差异导致误判。
    assert _classify_skip({"message": ""}, {"bug_id": "BUG-024"}) == "xfail"


def test_classify_precondition_skip() -> None:
    assert _classify_skip({"message": "Skip: 未配置 TEST_ACCOUNT"}) == "precondition"
