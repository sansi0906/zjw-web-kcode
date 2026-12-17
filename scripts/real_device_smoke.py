# -*- coding: utf-8 -*-
"""真机 20 条核心路由冒烟：adb 打开路由 + 截图 + 像素健康度 + 联系表。"""
from __future__ import annotations

import json
import subprocess
import time
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ADB = r"D:\dev\platform-tools\adb.exe"
SERIAL = "69fb5de6"
BASE = "http://127.0.0.1:3200"
OUT = Path("reports") / "real_device_smoke"
OUT.mkdir(parents=True, exist_ok=True)
REMOTE = "/sdcard/zjw_smoke.png"

CASES = [
    ("R01", "HOME TOP", "/", None),
    ("R02", "HOME BOTTOM", "/", "bottom"),
    ("R03", "SUPPLY HALL", "/supplyHall", None),
    ("R04", "SUPPLY BUILDING", "/supplyHall/search?productType=building_materials&rentalStatus=sale", None),
    ("R05", "SUPPLY PEOPLE", "/supplyHall/search?productType=people&rentalStatus=sale", None),
    ("R06", "SUPPLY EMPTY", "/supplyHall/searchResult?keyword=zzz999&status=material_sale&page=1", None),
    ("R07", "PRICE INFO", "/priceInfo", None),
    ("R08", "SMART BUILD", "/intelligentConstruction", None),
    ("R09", "TECH MORE", "/intelligentConstruction/technologyProductMoreData", None),
    ("R10", "ENTERPRISE MORE", "/intelligentConstruction/enterpriseProductMoreData", None),
    ("R11", "POLICY HOME", "/industryNews", None),
    ("R12", "POLICY DYNAMIC", "/industryNews?tab=policy_dynamics", None),
    ("R13", "POLICY INFO", "/industryNews?tab=policy_information", None),
    ("R14", "POLICY INTERPRET", "/industryNews?tab=policy_interpretation", None),
    ("R15", "ASSOCIATION", "/industryAssociation", None),
    ("R16", "ASSOC MORE", "/industryAssociation/moreData", None),
    ("R17", "FINANCE", "/finance", None),
    ("R18", "FINANCE DETAIL", "/finance/detail/project-financing", None),
    ("R19", "ACHIEVEMENT", "/achievementTransformation", None),
    ("R20", "KEY PROJECT", "/keyProject", None),
]


def adb(*args: str, check: bool = False) -> subprocess.CompletedProcess:
    return subprocess.run([ADB, "-s", SERIAL, *args], capture_output=True, text=True,
                          encoding="utf-8", errors="ignore", check=check)


def screen_stats(path: Path) -> dict:
    im = Image.open(path).convert("RGB")
    # 去掉浏览器地址栏和底部工具栏，只看网页内容区
    crop = im.crop((0, 280, im.width, 2240)).resize((270, 490)).convert("L")
    hist = crop.histogram()
    total = sum(hist)
    mean = sum(i * n for i, n in enumerate(hist)) / total
    var = sum((i - mean) ** 2 * n for i, n in enumerate(hist)) / total
    std = var ** 0.5
    colors = len(set(crop.getdata()))
    return {"width": im.width, "height": im.height, "mean": round(mean, 1),
            "std": round(std, 1), "colors": colors,
            "blank_suspect": std < 8 or colors < 25}


def url_text() -> str:
    adb("shell", "uiautomator", "dump", "/sdcard/zjw_ui.xml")
    p = subprocess.run([ADB, "-s", SERIAL, "shell", "cat", "/sdcard/zjw_ui.xml"],
                       capture_output=True, text=True, encoding="utf-8", errors="ignore")
    xml = p.stdout or ""
    marker = 'resource-id="com.android.browser:id/url"'
    if marker not in xml:
        return ""
    tail = xml.split(marker, 1)[1]
    return tail.split('text="', 1)[1].split('"', 1)[0] if 'text="' in tail else ""


def main() -> None:
    adb("reverse", "tcp:3200", "tcp:3200")
    results = []
    for cid, name, path, action in CASES:
        shot = OUT / f"{cid}.png"
        adb("shell", "am", "force-stop", "com.android.browser")
        adb("shell", "am", "start", "-W", "-a", "android.intent.action.VIEW",
            "-d", BASE + path, "com.android.browser")
        time.sleep(5)
        if action == "bottom":
            for _ in range(12):
                adb("shell", "input", "swipe", "540", "2050", "540", "500", "450")
                time.sleep(0.5)
            time.sleep(2)
        adb("shell", "screencap", "-p", REMOTE)
        adb("pull", REMOTE, str(shot))
        stats = screen_stats(shot)
        rec = {"id": cid, "name": name, "path": path, **stats,
               "url_text": url_text(), "screenshot": str(shot)}
        results.append(rec)
        print(cid, name, stats, rec["url_text"])

    # 4x5 联系表，便于人工一次看完整
    thumb_w, thumb_h = 270, 490
    sheet = Image.new("RGB", (thumb_w * 4, (thumb_h + 28) * 5), "white")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    for i, rec in enumerate(results):
        im = Image.open(rec["screenshot"]).convert("RGB")
        im = im.crop((0, 280, im.width, 2240)).resize((thumb_w, thumb_h))
        x, y = (i % 4) * thumb_w, (i // 4) * (thumb_h + 28)
        sheet.paste(im, (x, y + 28))
        draw.text((x + 4, y + 6), f"{rec['id']} {rec['name']}", fill="black", font=font)
    contact = OUT / "contact_sheet.png"
    sheet.save(contact)

    payload = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "device": SERIAL,
        "base": BASE,
        "total": len(results),
        "blank_suspect": sum(1 for r in results if r["blank_suspect"]),
        "contact_sheet": str(contact),
        "results": results,
    }
    (Path("reports") / "real_device_smoke.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        "# 真机核心路由冒烟（20 条）",
        "",
        f"- 时间：{payload['generated_at']}",
        f"- 设备：`{SERIAL}` / 1080×2400 / `com.android.browser`",
        "- 通道：`adb reverse tcp:3200 tcp:3200` + 本机 `dev_proxy.py`",
        f"- 结果：20 条全部完成截图，**{payload['blank_suspect']} 条空白可疑**（需人工看联系表确认）",
        "",
        "| 编号 | 路由 | 页面文本 | 内容区亮度/方差 | 空白可疑 | 截图 |",
        "|---|---|---|---|---|---|",
    ]
    for r in results:
        lines.append(
            f"| {r['id']} | `{r['path']}` | {r['url_text'] or '-'} | "
            f"{r['mean']} / {r['std']} | {'是' if r['blank_suspect'] else '否'} | "
            f"`{r['screenshot']}` |"
        )
    lines += ["", f"联系表：`{contact}`", "",
              "> 口径：本脚本验证真机可打开、页面有渲染内容；不等同于 830 条桌面仿真全量。空白可疑项需结合联系表人工确认。"]
    (Path("reports") / "real_device_smoke.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"[写出] {contact}；blank_suspect={payload['blank_suspect']}")


if __name__ == "__main__":
    main()
