# -*- coding: utf-8 -*-
"""只读数据真值适配器。

设计约束：
- 只允许 SELECT / WITH 查询，连接层再设置 READ ONLY，防止测试误写库；
- 连接参数统一取 `config.settings`，不在用例里散写 DSN；
- 只做“取真值”，断言仍留在用例里，便于失败定位；
- 数据库不可用时由 `truth` fixture 统一 skip，避免每条用例各写 try/except。
"""
from __future__ import annotations

import re
from contextlib import contextmanager
from typing import Any, Iterator, Sequence

from config.settings import settings

_IDENTIFIER = re.compile(r"^[a-z_][a-z0-9_]*$")


class Truth:
    def __init__(self) -> None:
        self.host = settings.db_host
        self.port = settings.db_port
        self.dbname = settings.db_name
        self.user = settings.db_user
        self.password = settings.db_password

    @contextmanager
    def _cursor(self) -> Iterator[Any]:
        import psycopg2

        conn = psycopg2.connect(
            host=self.host,
            port=self.port,
            dbname=self.dbname,
            user=self.user,
            password=self.password,
            connect_timeout=8,
        )
        try:
            conn.set_session(readonly=True, autocommit=True)
            with conn.cursor() as cur:
                yield cur
        finally:
            conn.close()

    @staticmethod
    def _check_sql(sql: str) -> None:
        head = (sql or "").lstrip().lower()
        if not head.startswith(("select", "with")):
            raise ValueError(f"只读真值适配器仅允许 SELECT/WITH: {sql[:60]}")

    def ping(self) -> None:
        with self._cursor() as cur:
            cur.execute("SELECT 1")
            cur.fetchone()

    def scalar(self, sql: str, params: Sequence[Any] | None = None) -> Any:
        self._check_sql(sql)
        with self._cursor() as cur:
            cur.execute(sql, params)
            row = cur.fetchone()
            return row[0] if row else None

    def rows(self, sql: str, params: Sequence[Any] | None = None) -> list[tuple]:
        self._check_sql(sql)
        with self._cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()

    def table_count(
        self,
        table: str,
        where: str = "1=1",
        params: Sequence[Any] | None = None,
    ) -> int:
        if not _IDENTIFIER.match(table):
            raise ValueError(f"非法表名: {table}")
        self._check_sql(f"select {where}")
        sql = f"SELECT count(*) FROM {table} WHERE {where}"
        return int(self.scalar(sql, params) or 0)
