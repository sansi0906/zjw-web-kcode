# -*- coding: utf-8 -*-
"""Edge 浏览器核心链路冒烟（独立脚本，不计入 830 条 pytest 基线）。"""
from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = os.environ.get("TEST_BASE_URL", "http://127.0.0.1:3200").rstrip("/")
OUT = Path("reports") / "edge_smoke"
OUT.mkdir(parents=True, exist_ok=True)

CASES = [
    ("EDGE-01", "/", "天津市建筑产业互联网平台"),
    ("EDGE-02", "/supplyHall", "供应"),
    ("EDGE-03", "/supplyHall/search?productType=building_materials&rentalStatus=sale", "建筑"),
    ("EDGE-04", "/priceInfo", "价格"),
    ("EDGE-05", "/intelligentConstruction", "智能建造"),
    ("EDGE-06", "/intelligentConstruction/technologyProductMoreData", "技术"),
    ("EDGE-07", "/industryNews", "产业"),
    ("EDGE-08", "/industryAssociation", "协会"),
    ("EDGE-09", "/industryAssociation/moreData", "协会"),
    ("EDGE-10", "/finance", "金融"),
    ("EDGE-11", "/achievementTransformation", "成果"),
    ("EDGE-12", "/keyProject", "项目"),
    ("EDGE-13", "/exhibitionActivity", "会展"),
    ("EDGE-14", "/demandPage", "需求"),
]


def main() -> None:
    results = []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True, args=["--disable-gpu"])
        ctx = browser.new_context(viewport={"width": 1920, "height": 1080}, locale="zh-CN")
        page = ctx.new_page()
        for cid, path, keyword in CASES:
            rec = {"id": cid, "path": path, "keyword": keyword}
            try:
                resp = page.goto(BASE + path, wait_until="domcontentloaded", timeout=45000)
                page.wait_for_timeout(1800)
                body = page.evaluate("() => document.body.innerText || ''")
                rec.update({
                    "status": resp.status if resp else None,
                    "title": page.title(),
                    "body_len": len(body),
                    "keyword_hit": keyword in body,
                    "articles": page.locator("article").count(),
                    "imgs": page.locator("img").count(),
                })
                rec["ok"] = bool(
                    (rec["status"] or 0) < 400
                    and rec["body_len"] >= 120
                    and rec["keyword_hit"]
                )
                shot = OUT / f"{cid}.png"
                page.screenshot(path=str(shot), full_page=False)
                rec["screenshot"] = str(shot)
            except Exception as exc:
                rec.update({"ok": False, "error": str(exc)[:300]})
            results.append(rec)
            print(cid, "PASS" if rec.get("ok") else "FAIL", rec.get("status"), rec.get("body_len"), rec.get("error", ""))
        ctx.close()
        browser.close()

    payload = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "browser": "Microsoft Edge (channel=msedge)",
        "base": BASE,
        "total": len(results),
        "passed": sum(1 for r in results if r.get("ok")),
        "failed": sum(1 for r in results if not r.get("ok")),
        "results": results,
    }
    (Path("reports") / "edge_smoke.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    lines = [
        "# Edge 浏览器核心链路冒烟",
        "",
        f"- 时间：{payload['generated_at']}",
        f"- 浏览器：{payload['browser']}",
        f"- 结果：**{payload['passed']} passed / {payload['failed']} failed / {payload['total']} total**",
        "",
        "| 编号 | 路由 | 状态码 | 正文长度 | 关键词 | 截图 | 结论 |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in results:
        lines.append(
            f"| {r['id']} | `{r['path']}` | {r.get('status','-')} | {r.get('body_len','-')} | "
            f"{'命中' if r.get('keyword_hit') else '未命中'} | `{r.get('screenshot','-')}` | "
            f"{'PASS' if r.get('ok') else 'FAIL'} |"
        )
    lines += ["", "> 说明：本脚本只验证 Edge 下核心路由可打开、正文非空、关键词命中，不替代 830 条全量回归。"]
    (Path("reports") / "edge_smoke.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"[写出] reports/edge_smoke.json / edge_smoke.md；{payload['passed']} passed, {payload['failed']} failed")


if __name__ == "__main__":
    main()
