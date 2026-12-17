"""智建网数据库质量只读巡检。

只执行 SELECT，不修改任何数据。输出 JSON 供报告和回归使用。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import psycopg2

from config.settings import settings

DB: dict[str, Any] = dict(
    host=settings.db_host,
    port=settings.db_port,
    dbname=settings.db_name,
    user=settings.db_user,
    password=settings.db_password,
    connect_timeout=8,
)


def main() -> int:
    conn = psycopg2.connect(**DB)
    conn.set_session(readonly=True, autocommit=True)
    cur = conn.cursor()
    results: list[dict] = []

    def check(key: str, title: str, sql: str, level: str = "fail", detail: str = "") -> None:
        cur.execute(sql)
        rows = cur.fetchall()
        count = rows[0][0] if sql.lstrip().lower().startswith("select count(") else len(rows)
        results.append(
            {
                "key": key,
                "title": title,
                "count": count,
                "level": "pass" if count == 0 else level,
                "detail": detail,
                "samples": rows[:5] if count else [],
            }
        )

    check(
        "dict_type_duplicate",
        "字典类型 dict_type 重复",
        "select dict_type, count(*) from sys_dict_type where deleted=0 group by 1 having count(*)>1",
    )
    check(
        "dict_data_orphan",
        "字典数据挂到不存在的字典类型",
        "select count(*) from sys_dict_data d left join sys_dict_type t on t.id=d.dict_type_id and t.deleted=0 "
        "where d.deleted=0 and t.id is null",
    )
    check(
        "dict_data_duplicate",
        "同一字典类型下 dict_value 重复",
        "select dict_type_id, dict_value, count(*) from sys_dict_data where deleted=0 group by 1,2 having count(*)>1",
    )
    check(
        "credit_code_duplicate",
        "企业统一社会信用代码重复",
        "select credit_code, count(*) from enterprise_info where deleted=0 and credit_code is not null "
        "and credit_code<>'' group by 1 having count(*)>1",
    )
    check(
        "user_phone_duplicate",
        "用户手机号重复",
        "select mobile, count(*) from sys_user where deleted=0 group by 1 having count(*)>1",
    )
    check(
        "member_relation_duplicate",
        "企业-协会会员关系重复",
        "select enterprise_id, ass_id, count(*) from enterprise_association_ref where deleted=0 "
        "group by 1,2 having count(*)>1",
    )

    status_domains = [
        ("banner_config", "enabled_status", (0, 1)),
        ("supply_banner_config", "enabled_status", (0, 1)),
        ("hot_word", "enabled_status", (0, 1)),
        ("industry_service_config", "enabled_status", (0, 1)),
        ("common_problems", "status", (0, 1)),
        ("popup", "enabled", (0, 1)),
        ("exhibition_activity", "enabled_status", (0, 1)),
        ("finance_product_type", "enabled", (0, 1)),
        ("news_technology_product", "status", (0, 1)),
        ("robot_type", "enabled", (0, 1)),
        ("robot_info", "enabled", (0, 1)),
        ("news_info", "enabled_status", (0, 1)),
        ("project_case_info", "status", (0, 1)),
    ]
    for table, column, allowed in status_domains:
        check(
            f"status_domain_{table}",
            f"{table}.{column} 非法状态值",
            f"select {column}, count(*) from {table} where deleted=0 and {column} not in {allowed} group by 1",
        )

    for table, column in [("material", "price"), ("equipment", "price"), ("worker", "expected_salary")]:
        check(
            f"price_invalid_{table}",
            f"{table}.{column} 非数字或负数",
            f"select count(*) from {table} where deleted=0 and {column} is not null and {column}<>'' and "
            f"({column} !~ '^[0-9]+(\\.[0-9]+)?$' or {column}::numeric<0)",
        )

    check(
        "project_release_without_time",
        "项目已发布但 publish_time 为空",
        "select id, project_title from project_info where deleted=0 and status='release' and publish_time is null",
        level="warning",
        detail="两条历史测试项目，未进入公开列表前置条件确认",
    )
    check(
        "enterprise_enabled_not_pass",
        "企业启用但审核未通过",
        "select id, name, review_status from enterprise_info where deleted=0 and status=1 "
        "and review_status<>'review_pass'",
        level="warning",
        detail="公开分页与详情均强制 review_pass + status=1，当前不对外暴露",
    )
    check(
        "member_relation_deleted_enterprise",
        "有效会员关系指向已删除企业",
        "select r.id, r.enterprise_id, r.ass_id from enterprise_association_ref r "
        "left join enterprise_info e on e.id=r.enterprise_id where r.deleted=0 and (e.id is null or e.deleted=1)",
        level="warning",
        detail="历史关系，公开会员列表按企业审核状态过滤，当前不展示",
    )

    cur.execute("select to_regclass('public.sys_sensitive_words')")
    sensitive_exists = cur.fetchone()[0] is not None
    results.append(
        {
            "key": "sys_sensitive_words_missing",
            "title": "敏感词表 sys_sensitive_words 不存在",
            "count": 0 if sensitive_exists else 1,
            "level": "pass" if sensitive_exists else "fail",
            "detail": "对应 BUG-039，管理员访问也返回 500101",
            "samples": [],
        }
    )

    missing_pk = []
    for table in ["material", "worker", "project_info", "project_case_info"]:
        cur.execute(
            "select count(*) from pg_indexes where schemaname='public' and tablename=%s "
            "and indexdef ilike '%%primary key%%'",
            (table,),
        )
        if cur.fetchone()[0] == 0:
            missing_pk.append(table)
    results.append(
        {
            "key": "business_table_missing_pk",
            "title": "核心业务表缺少主键",
            "count": len(missing_pk),
            "level": "warning" if missing_pk else "pass",
            "detail": "依赖应用层生成 ID；当前抽查无重复 ID，但数据库层无唯一约束",
            "samples": missing_pk,
        }
    )

    summary = {
        "total": len(results),
        "pass": sum(1 for r in results if r["level"] == "pass"),
        "fail": sum(1 for r in results if r["level"] == "fail"),
        "warning": sum(1 for r in results if r["level"] == "warning"),
        "results": results,
    }
    out = Path(__file__).resolve().parents[2] / "reports" / "p9_db_quality.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("total", "pass", "fail", "warning")}, ensure_ascii=False))
    for r in results:
        if r["level"] != "pass":
            print(f"[{r['level']}] {r['title']} count={r['count']} samples={r['samples']}")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
