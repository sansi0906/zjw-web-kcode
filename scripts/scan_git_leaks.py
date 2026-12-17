# -*- coding: utf-8 -*-
"""扫描即将进入 Git 的文件（tracked + untracked，排除 .gitignore）。"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

ROOT = Path(r"E:\zjw-web-kcode")
PATTERNS = {
    "fixed_174": re.compile(r"1741234\d{4}"),
    "internal_ip": re.compile(
        r"\b(?:10\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])|192\.168)\.\d{1,3}\.\d{1,3}\b"
    ),
    "db_weak_pwd": re.compile(r"password\s*[=:]\s*['\"]?\d{6}\b", re.I),
    "phone_like": re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)"),
}
SKIP_SUFFIX = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".woff", ".woff2", ".ttf", ".zip", ".pdf", ".xlsx", ".xls"}
SKIP_FILES = {"scripts/scan_git_leaks.py"}
PLACEHOLDER_PHONES = ("13800000000", "13800138000", "17400000000")


def git_files() -> list[Path]:
    out = subprocess.check_output(
        ["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=ROOT
    )
    return [ROOT / p for p in out.decode("utf-8").split("\0") if p]


def main() -> int:
    hits: list[tuple[str, str, int, str]] = []
    for path in git_files():
        if not path.is_file() or path.suffix.lower() in SKIP_SUFFIX:
            continue
        rel = str(path.relative_to(ROOT)).replace("\\", "/")
        if rel in SKIP_FILES:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            for name, rx in PATTERNS.items():
                if name == "phone_like" and any(p in line for p in PLACEHOLDER_PHONES):
                    continue
                if rx.search(line):
                    hits.append((name, str(path.relative_to(ROOT)), lineno, line.strip()[:160]))
    if not hits:
        print("OK: 0 sensitive hits in files that would enter Git")
        return 0
    for name, path, lineno, line in hits:
        print(f"{name}\t{path}:{lineno}\t{line}")
    print(f"\nTOTAL {len(hits)} hits")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
