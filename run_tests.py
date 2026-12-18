"""
运行测试并生成报告的主脚本
用法:
    python run_tests.py --tester "测试人员姓名" --remark "测试备注"
    python run_tests.py --env staging --headless
    python run_tests.py --screenshot-all
    python run_tests.py --parallel 4
    python run_tests.py --web-only
    python run_tests.py --h5-only
    python run_tests.py --unit-only
"""
from __future__ import annotations

import os
import sys

# 确保子进程与终端输出使用 UTF-8，避免 Windows 控制台乱码
os.environ.setdefault("PYTHONIOENCODING", "utf-8")
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
if hasattr(sys.stderr, "reconfigure"):
    try:
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

import subprocess
import argparse
import shutil
import datetime

from config.settings import ENV_CHOICES, settings
from support.allure_report import generate_html_report
from support.bug_list import generate_bug_list


def clean_reports(reports_dir: str, run_dir: str) -> None:
    """清理旧的报告文件（仅清理当前运行目录）"""
    print(f"准备报告目录: {run_dir}")

    allure_results = os.path.join(run_dir, "allure-results")
    os.makedirs(allure_results, exist_ok=True)

    html_dir = os.path.join(run_dir, "html")
    os.makedirs(html_dir, exist_ok=True)


def clean_all(reports_dir: str, keep_days: int = 7) -> None:
    """清理超过 keep_days 天的旧运行目录、截图、日志和 BUG 清单"""
    import time

    cutoff = time.time() - (keep_days * 24 * 3600)
    cleaned = 0

    # 清理 reports/ 下的旧运行目录
    if os.path.isdir(reports_dir):
        for name in os.listdir(reports_dir):
            path = os.path.join(reports_dir, name)
            if os.path.isdir(path) and name.startswith("run_"):
                try:
                    mtime = os.path.getmtime(path)
                    if mtime < cutoff:
                        shutil.rmtree(path)
                        cleaned += 1
                        print(f"  清理旧运行目录: {path}")
                except Exception as e:
                    print(f"  清理失败 {path}: {e}")

    # 清理旧截图（按时间戳子目录）
    screenshots_dir = os.path.join(reports_dir, "screenshots")
    if os.path.isdir(screenshots_dir):
        for name in os.listdir(screenshots_dir):
            path = os.path.join(screenshots_dir, name)
            if os.path.isdir(path) and name.startswith("run_"):
                try:
                    mtime = os.path.getmtime(path)
                    if mtime < cutoff:
                        shutil.rmtree(path)
                        cleaned += 1
                        print(f"  清理旧截图目录: {path}")
                except Exception as e:
                    print(f"  清理失败 {path}: {e}")

    # 清理旧日志
    logs_dir = os.path.join(os.path.dirname(reports_dir), "logs")
    if os.path.isdir(logs_dir):
        for name in os.listdir(logs_dir):
            path = os.path.join(logs_dir, name)
            if os.path.isfile(path):
                try:
                    mtime = os.path.getmtime(path)
                    if mtime < cutoff:
                        os.remove(path)
                        cleaned += 1
                        print(f"  清理旧日志: {path}")
                except Exception as e:
                    print(f"  清理失败 {path}: {e}")

    # 清理旧 BUG 清单
    bugs_dir = os.path.join(os.path.dirname(reports_dir), "bugs")
    if os.path.isdir(bugs_dir):
        for name in os.listdir(bugs_dir):
            path = os.path.join(bugs_dir, name)
            if os.path.isfile(path):
                try:
                    mtime = os.path.getmtime(path)
                    if mtime < cutoff:
                        os.remove(path)
                        cleaned += 1
                        print(f"  清理旧 BUG 清单: {path}")
                except Exception as e:
                    print(f"  清理失败 {path}: {e}")

    print(f"共清理 {cleaned} 个旧文件/目录（保留 {keep_days} 天内）")


def run_tests(
    tester: str = "",
    remark: str = "",
    screenshot_all: bool = False,
    reports_dir: str = "",
    viewport_width: int | None = None,
    viewport_height: int | None = None,
    test_url: str = "",
    env_name: str | None = None,
    headless: bool | None = None,
    headed: bool = False,
    parallel: int | None = None,
    run_dir: str = "",
    platform: str | None = None,
    device_name: str = "",
    mobile: bool = False,
    suite: str = "all",
) -> tuple[int, str]:
    """运行测试，返回 (exit_code, run_dir)"""
    if mobile:
        platform = "h5"

    viewport_width = viewport_width or settings.viewport_width
    viewport_height = viewport_height or settings.viewport_height
    parallel = parallel if parallel is not None else settings.parallel_workers
    reports_dir = reports_dir or settings.reports_dir

    if platform in ("h5", "mobile"):
        viewport_width = 375
        viewport_height = 812
        # H5/mobile 未指定设备时，自动使用默认移动设备进行真正设备仿真
        if not device_name:
            device_name = "iPhone 12"

    print("\n" + "=" * 60)
    print("开始运行测试...")
    print(f"环境: {env_name or settings.env_name}")
    print(f"测试地址: {test_url or settings.base_url}")
    if device_name:
        print(f"设备: {device_name} (platform={platform or settings.platform})")
    else:
        print(f"视口: {viewport_width}x{viewport_height}")
    print(f"无头模式: {settings.browser_config.headless}")
    print(f"并行数: {parallel}")
    print(f"用例范围: {suite}")
    if screenshot_all:
        print("截图模式: 全部测试截图")
    print("=" * 60 + "\n")

    # 生成唯一运行目录
    if not run_dir:
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        run_name = f"run_{timestamp}"
        run_dir = os.path.join(reports_dir, run_name)

    # 设置环境变量
    env = os.environ.copy()
    env["REPORT_NAME"] = os.path.basename(run_dir)
    env["SCREENSHOT_DIR"] = os.path.join(reports_dir, "screenshots", os.path.basename(run_dir))

    # 构建 pytest 命令
    targets = {
        "web": "tests/web",
        "h5": "tests/h5",
        "unit": "tests/unit",
    }
    target = targets.get(suite, "tests/")
    cmd = [
        sys.executable, "-m", "pytest",
        target,
        "-v",
        "--tb=short",
        "--alluredir", os.path.join(run_dir, "allure-results"),
        "--viewport-width", str(viewport_width),
        "--viewport-height", str(viewport_height),
    ]

    if env_name:
        cmd.extend(["--env", env_name])
    if tester:
        cmd.extend(["--tester", tester])
    if remark:
        cmd.extend(["--remark", remark])
    if screenshot_all:
        cmd.append("--screenshot-all")
    if test_url:
        cmd.extend(["--test-url", test_url])
    if headed:
        cmd.append("--no-headless")
    elif headless:
        cmd.append("--headless")
    if parallel > 1:
        print(
            "提示: --parallel/-n 依赖 pytest-xdist；将自动追加 -m \"not serial\"，"
            "跳过 shared_page 等有状态用例，避免并行 flaky。"
        )
        cmd.extend(["-m", "not serial", "-n", str(parallel)])
    if platform:
        cmd.extend(["--platform", platform])
    if device_name:
        cmd.extend(["--device-name", device_name])
    if mobile:
        cmd.append("--mobile")

    # 运行测试
    result = subprocess.run(cmd, cwd=os.path.dirname(__file__), env=env)
    return result.returncode, run_dir


def open_report(run_dir: str) -> None:
    """使用 allure serve 打开报告"""
    import webbrowser
    import subprocess
    import time

    allure_results = os.path.join(run_dir, "allure-results")
    if not os.path.exists(allure_results):
        print("Allure 结果目录不存在，跳过打开报告")
        return

    print(f"\n正在启动 Allure 服务: {allure_results}")

    # 启动 allure serve
    try:
        proc = subprocess.Popen(
            ["allure", "serve", allure_results],
            shell=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        # 等待服务启动
        time.sleep(3)

        # 尝试打开浏览器
        webbrowser.open("http://localhost:8080")
        print("Allure 服务已启动，浏览器访问: http://localhost:8080")
        print(f"(进程 PID: {proc.pid})")
    except Exception as e:
        print(f"启动 Allure 服务失败: {e}")
        print("请手动运行: allure serve " + allure_results)



def main() -> int:
    """主函数"""
    parser = argparse.ArgumentParser(
        description="天津市建筑产业互联网平台 - Web UI 自动化测试运行器",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
    python run_tests.py
    python run_tests.py --tester "张三" --remark "冒烟测试"
    python run_tests.py --env staging --headless
    python run_tests.py --screenshot-all
    python run_tests.py --parallel 4
    python run_tests.py --test-url "<TEST_BASE_URL>"
    python run_tests.py --clean-old --keep-days 7
        """,
    )

    parser.add_argument("--tester", default="", help="测试人员姓名")
    parser.add_argument("--remark", default="", help="测试备注信息")
    parser.add_argument("--screenshot-all", action="store_true", default=False,
                        help="对所有测试截图")
    parser.add_argument("--no-clean", action="store_true", help="不清理旧报告")
    parser.add_argument("--no-open", action="store_true", help="不自动打开报告")
    parser.add_argument("--clean-old", action="store_true", default=False,
                        help="清理超过7天的旧运行目录、截图、日志和BUG清单")
    parser.add_argument("--keep-days", type=int, default=7,
                        help="清理旧文件时保留的天数，默认7天")
    parser.add_argument("--reports-dir", default=None,
                        help="报告目录（默认取 REPORTS_DIR）")
    parser.add_argument("--viewport-width", type=int, default=None,
                        help="浏览器视口宽度（默认取 VIEWPORT_WIDTH）")
    parser.add_argument("--viewport-height", type=int, default=None,
                        help="浏览器视口高度（默认取 VIEWPORT_HEIGHT）")
    parser.add_argument("--test-url", default="", help="测试地址（覆盖环境配置）")
    parser.add_argument("--env", default=None, choices=list(ENV_CHOICES),
                        help="测试环境，默认取 TEST_ENV")
    parser.add_argument("--headless", action="store_true", default=None,
                        help="强制无头模式（覆盖 BROWSER_HEADLESS）")
    parser.add_argument("--no-headless", action="store_true", default=False,
                        help="强制有头模式（覆盖 BROWSER_HEADLESS）")
    parser.add_argument("--platform", default=None, choices=["web", "h5", "mobile"],
                        help="运行平台: web / h5 / mobile（默认取 PLATFORM）")
    parser.add_argument("--device-name", default="",
                        help="Playwright 设备名称（如 'iPhone 12', 'iPhone 12 Pro', 'Pixel 5'）")
    parser.add_argument("--mobile", action="store_true", help="等价于 --platform h5（快捷参数）")
    suite_group = parser.add_mutually_exclusive_group()
    suite_group.add_argument("--web-only", action="store_true",
                             help="只运行 tests/web（PC Web 用例）")
    suite_group.add_argument("--h5-only", action="store_true",
                             help="只运行 tests/h5（H5 用例，自动使用 h5 平台）")
    suite_group.add_argument("--unit-only", action="store_true",
                             help="只运行 tests/unit（不启动浏览器）")
    parser.add_argument("--parallel", type=int, default=None,
                        help="并行运行数（默认取 PARALLEL_WORKERS），1=不并行")

    args = parser.parse_args()

    reports_dir = args.reports_dir or settings.reports_dir

    # 每次运行使用独立目录，默认不清空历史报告
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    run_name = f"run_{timestamp}"
    run_dir = os.path.join(reports_dir, run_name)

    # 仅清理当前运行目录，不影响历史记录
    clean_reports(reports_dir, run_dir)

    # 可选：清理超过 N 天的旧运行目录、截图、日志、BUG清单
    if args.clean_old:
        clean_all(reports_dir, keep_days=args.keep_days)

    suite = "web" if args.web_only else "h5" if args.h5_only else "unit" if args.unit_only else "all"
    platform = args.platform
    if suite == "web" and not platform:
        platform = "web"
    elif suite == "h5" and not platform:
        platform = "h5"

    exit_code, actual_run_dir = run_tests(
        tester=args.tester,
        remark=args.remark,
        screenshot_all=args.screenshot_all,
        reports_dir=reports_dir,
        viewport_width=args.viewport_width,
        viewport_height=args.viewport_height,
        test_url=args.test_url,
        env_name=args.env,
        headless=args.headless,
        headed=args.no_headless,
        parallel=args.parallel,
        platform=platform,
        device_name=args.device_name,
        mobile=args.mobile,
        suite=suite,
    )

    report_file = generate_html_report(
        tester=args.tester,
        remark=args.remark,
        run_dir=actual_run_dir,
    )

    # 生成 BUG 清单
    bug_file = generate_bug_list(
        run_dir=actual_run_dir,
        tester=args.tester,
        remark=args.remark,
    )

    if not args.no_open and report_file and os.path.exists(report_file):
        open_report(actual_run_dir)

    print("\n" + "=" * 60)
    print("测试完成!")
    if report_file:
        print(f"Allure HTML 报告: {report_file}")
    if bug_file:
        print(f"BUG 清单: {bug_file}")
    print(f"运行目录: {actual_run_dir}")
    print(f"Allure 结果目录: {os.path.join(actual_run_dir, 'allure-results')}")
    print(f"截图目录: {os.environ.get('SCREENSHOT_DIR', os.path.join(reports_dir, 'screenshots', run_name))}")
    print("=" * 60)

    return exit_code


if __name__ == "__main__":
    sys.exit(main())
