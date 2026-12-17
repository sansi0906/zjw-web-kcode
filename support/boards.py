# -*- coding: utf-8 -*-
"""板块注册表：把「首页专用」的框架脚本变成「按板块遍历」。

新增一个板块的顺序（改版/扩展都用这一条路）：
1. 在 boards.yaml 加一条（key / prefix / 状态 / web 与 h5 的路由与用例文件 / 用例表 / sheet 名）；
2. 新建 data/site/<key>_web.yaml、<key>_h5.yaml（结构事实 + 基线 + known_issues）；
3. 新建 pages/components/<key>.py（只读事实）与 tests/web|h5 下的用例文件；
4. 三脚本无需改动，自动纳入审计 / 对账 / BUG 清单。

编号约定：首页沿用 WEB-001 / H5-001；新板块用「板块前缀-端-序号」，
例如 SUP-W-001（供应大厅 Web）、SUP-H-001（供应大厅 H5），端信息写进编号，
避免同一板块两端抢号。
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
BOARDS_FILE = ROOT / "data" / "site" / "boards.yaml"

# 新板块编号正则片段（首页沿用两位端名 WEB/H5）
BOARD_PREFIXES = ("SUP", "IC", "PRC", "FIN", "POL", "ASN", "ACH")


@lru_cache(maxsize=1)
def _data() -> dict:
    if not BOARDS_FILE.exists():
        raise FileNotFoundError(f"板块注册表不存在: {BOARDS_FILE}")
    with open(BOARDS_FILE, encoding="utf-8") as f:
        return yaml.safe_load(f)


def all_boards() -> list[dict]:
    return list(_data()["boards"])


def active_boards() -> list[dict]:
    return [b for b in all_boards() if b.get("status") == "active"]


def get(key: str) -> dict:
    for b in all_boards():
        if b["key"] == key:
            return b
    raise KeyError(f"未注册的板块: {key}")


def site_name(key: str, side: str) -> str:
    """板块数据文件基名：home_web / supply_hall_h5"""
    return f"{key}_{side}"


def case_file(board: dict) -> Path:
    return ROOT / board["cases"]


def sheet(board: dict, side: str) -> str:
    return board["sheets"][side]


def id_regex() -> str:
    """全局用例编号正则（供审计/对账共用）"""
    return r"(?:WEB|H5)-\d{3}|(?:%s)-[WH]-\d{3}" % "|".join(BOARD_PREFIXES)


def prefix_of(board: dict) -> str | None:
    """返回板块编号前缀；首页返回 None（用 WEB/H5）"""
    return board.get("prefix")


def case_id(board: dict, side: str, seq: int) -> str:
    """生成编号：home 走 WEB/H5，其余走 前缀-W/H-序号"""
    if not prefix_of(board):
        return f"{'WEB' if side == 'web' else 'H5'}-{seq:03d}"
    return f"{prefix_of(board)}-{'W' if side == 'web' else 'H'}-{seq:03d}"


def _tests_path(board: dict, side: str) -> Path:
    return ROOT / board[side]["tests"]


def web_tests(board: dict) -> Path:
    return _tests_path(board, "web")


def h5_tests(board: dict) -> Path:
    return _tests_path(board, "h5")


def junit(board: dict, side: str) -> Path:
    """该端 junit 文件路径（落 reports 目录）"""
    return ROOT / "reports" / board[side].get("junit", f"junit_{board['key']}_{side}.xml")
