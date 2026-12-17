# -*- coding: utf-8 -*-
"""原子写文件工具：避免进程中断留下半截 JSON。"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from playwright.sync_api import BrowserContext


def atomic_write_json(path: Path | str, data: Any) -> Path:
    """同目录临时文件写完后 os.replace，保证读者看到的是完整文件。"""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        dir=str(target.parent),
        prefix=f".{target.name}.",
        suffix=".tmp",
    )
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, target)
        return target
    finally:
        if tmp.exists():
            tmp.unlink(missing_ok=True)


def save_storage_state(context: BrowserContext, path: Path | str) -> Path:
    """把浏览器登录态原子写入指定路径。"""
    return atomic_write_json(path, context.storage_state())
