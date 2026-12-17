# -*- coding: utf-8 -*-
from __future__ import annotations

from pathlib import Path

from support.bug_list import generate_route_matrix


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
