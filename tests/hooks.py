# -*- coding: utf-8 -*-
"""pytest hooks：参数、Allure 环境、用例编号、截图与汇总。"""
from __future__ import annotations

import os
from pathlib import Path

import allure
import pytest

from config.settings import ENV_CHOICES, settings
from tests.fixtures.browser import init_directories


def pytest_addoption(parser: pytest.Parser) -> None:
    """添加自定义命令行参数。默认值 None 表示不覆盖环境变量/配置。"""
    parser.addoption("--env", action="store", default=None,
                     choices=list(ENV_CHOICES),
                     help=f"测试环境: {' / '.join(ENV_CHOICES)}（默认取 TEST_ENV）")
    parser.addoption("--tester", action="store", default=None, help="测试人员姓名")
    parser.addoption("--remark", action="store", default=None, help="测试备注")
    parser.addoption("--screenshot-all", action="store_true", default=False,
                     help="对所有测试截图（包括通过的测试）")
    parser.addoption("--viewport-width", type=int, default=None,
                     help="浏览器视口宽度（默认取 VIEWPORT_WIDTH）")
    parser.addoption("--viewport-height", type=int, default=None,
                     help="浏览器视口高度（默认取 VIEWPORT_HEIGHT）")
    parser.addoption("--h5-device", action="store", default="iPhone 12",
                     help="H5 设备仿真名称（Playwright devices，如 iPhone 12 / Pixel 5）")
    parser.addoption("--test-url", action="store", default=None,
                     help="测试地址（覆盖环境配置）")
    parser.addoption("--headless", action="store_true", default=None,
                     help="无头模式运行（覆盖 BROWSER_HEADLESS）")
    parser.addoption("--no-headless", action="store_true", default=False,
                     help="有头模式运行（覆盖 BROWSER_HEADLESS）")
    parser.addoption("--platform", action="store", default=None,
                     choices=["web", "h5", "mobile"],
                     help="运行平台: web / h5 / mobile（默认取 PLATFORM）")
    parser.addoption("--device-name", action="store", default=None,
                     help="Playwright 设备名称（如 'iPhone 12', 'Pixel 5', 'iPad'）")
    parser.addoption("--mobile", action="store_true", default=False,
                     help="等价于 --platform h5（快捷参数）")
    parser.addoption("--visual", action="store_true", default=False,
                     help="启用视觉回归对比（默认关闭，需先生成基线）")
    parser.addoption("--visual-baseline", action="store", default="reports/visual/baseline",
                     help="视觉回归基线目录")
    parser.addoption("--visual-threshold", type=float, default=0.01,
                     help="视觉差异容忍比例（0~1，默认 1%%）")
    parser.addoption("--readonly", action="store_true", default=False,
                     help="生产只读模式：仅运行白名单用例，并拦截非 GET 请求")
    parser.addoption("--prod-safe-manifest", action="store", default="config/prod_safe_cases.txt",
                     help="生产只读白名单文件（相对项目根目录）")


def pytest_configure(config: pytest.Config) -> None:
    """命令行参数按需覆盖配置，并写入 Allure 环境信息。"""
    init_directories()

    env_name = config.getoption("--env")
    if env_name:
        settings.env_name = env_name

    test_url = config.getoption("--test-url")
    if test_url:
        settings.base_url_override = test_url

    if config.getoption("--readonly") or settings.readonly:
        settings.readonly = True

    if settings.env_name == "prod" and not settings.readonly:
        raise pytest.UsageError(
            "检测到 TEST_ENV=prod 但未启用只读模式。生产环境只允许执行白名单只读回归，"
            "请追加 --readonly（或设置 TEST_READONLY=true）后重试。"
        )

    if config.getoption("--no-headless"):
        settings.browser_headless = False
    else:
        headless = config.getoption("--headless")
        if headless is not None:
            settings.browser_headless = headless

    platform = config.getoption("--platform")
    if config.getoption("--mobile"):
        platform = "h5"
    if platform:
        settings.platform = platform

    device_name = config.getoption("--device-name")
    if device_name is not None:
        settings.device = device_name

    viewport_width = config.getoption("--viewport-width")
    if viewport_width:
        settings.viewport_width = viewport_width
    viewport_height = config.getoption("--viewport-height")
    if viewport_height:
        settings.viewport_height = viewport_height

    tester = config.getoption("--tester")
    if tester:
        settings.tester = tester
    remark = config.getoption("--remark")
    if remark:
        settings.remark = remark

    config.option.reruns = settings.reruns
    config.option.reruns_delay = settings.reruns_delay

    if getattr(config.option, "numprocesses", None) not in (None, 0, 1):
        if not config.option.markexpr:
            raise pytest.UsageError(
                "检测到 pytest-xdist 并行执行但未指定 -m。"
                "存在 serial 共享页面/有状态用例，请使用: pytest -n auto -m \"not serial\""
            )

    env_file = Path(settings.reports_dir) / "allure-results" / "environment.properties"
    env_file.parent.mkdir(parents=True, exist_ok=True)
    numproc = getattr(config.option, "numprocesses", None)
    marker_expr = getattr(config.option, "markexpr", "") or ""
    with open(env_file, "w", encoding="utf-8") as f:
        f.write(f"环境={settings.env_name}\n")
        f.write(f"测试地址={settings.base_url}\n")
        f.write(f"浏览器={settings.browser_config.browser_type}\n")
        f.write(f"无头模式={settings.browser_config.headless}\n")
        f.write(f"平台={settings.platform}\n")
        f.write(f"只读模式={'是' if settings.readonly else '否'}\n")
        if settings.device:
            f.write(f"设备={settings.device}\n")
        f.write(f"视口={settings.viewport_width}x{settings.viewport_height}\n")
        f.write(f"测试人员={settings.tester or '未指定'}\n")
        f.write(f"备注={settings.remark or '无'}\n")
        f.write(f"xdist_workers={numproc if numproc is not None else 'off'}\n")
        f.write(f"marker_expr={marker_expr or '(none)'}\n")


def _take_screenshot(page, item: pytest.Item, status: str) -> str:
    """截图并附加到 Allure。"""
    try:
        import datetime

        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        test_name = item.name.replace("::", "_").replace(".", "_")
        prefix = "通过" if status == "passed" else "失败"
        filename = f"{prefix}_{test_name}_{timestamp}.png"

        screenshot_dir = Path(os.environ.get("SCREENSHOT_DIR", settings.screenshots_dir))
        path = screenshot_dir / filename
        path.parent.mkdir(parents=True, exist_ok=True)

        target_page = page.context.pages[-1] if len(page.context.pages) > 1 else page
        target_page.screenshot(path=str(path), full_page=True)

        with open(path, "rb") as f:
            allure.attach(
                f.read(),
                name=f"{prefix}截图",
                attachment_type=allure.attachment_type.PNG,
            )
        return str(path)
    except Exception as e:
        print(f"截图失败: {e}")
        return ""


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo):
    """测试执行后生成报告。"""
    outcome = yield
    report = outcome.get_result()

    if report.when == "call":
        page_obj = getattr(item, "page", None)
        if not page_obj:
            try:
                page_obj = item.funcargs.get("page")
            except Exception:
                page_obj = None
        if page_obj:
            screenshot_all = item.config.getoption("--screenshot-all", default=False)
            if report.failed and settings.screenshot_on_failure:
                _take_screenshot(page_obj, item, "failed")
                try:
                    allure.attach(
                        str(getattr(page_obj, "url", "")),
                        name="失败时URL",
                        attachment_type=allure.attachment_type.TEXT,
                    )
                except Exception:
                    pass
            elif screenshot_all:
                _take_screenshot(page_obj, item, "passed")

        duration = call.duration if hasattr(call, "duration") else 0
        allure.attach(
            f"{duration:.2f}秒",
            name="执行时长",
            attachment_type=allure.attachment_type.TEXT,
        )


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_setup(item: pytest.Item) -> None:
    """测试开始前记录模块信息。"""
    module_name = item.module.__name__ if hasattr(item, "module") else "未知模块"
    feature = module_name.replace("test_", "").replace("_", " ")
    allure.dynamic.feature(feature.title())

    if hasattr(item, "function") and item.function.__doc__:
        allure.dynamic.description(item.function.__doc__)

    kb = item.get_closest_marker("known_bug")
    if kb:
        bug = kb.args[0] if kb.args else "UNMAPPED"
        allure.dynamic.label("bug_id", str(bug))


READONLY_FORBIDDEN_FIXTURES = {
    "auth_state_pc",
    "auth_state_h5",
    "role_auth_state",
    "logged_in_page",
    "h5_logged_in_page",
    "enterprise_page",
    "association_page",
    "admin_page",
    "operator_page",
    "gov_page",
}


def _readonly_manifest_path(raw: str) -> Path:
    path = Path(raw)
    if not path.is_absolute():
        path = Path(__file__).resolve().parent.parent / path
    return path


def _matches_readonly(nodeid: str, entry: str) -> bool:
    """白名单项支持：文件/目录、file::test、file::test[param]。"""
    entry = entry.strip().replace("\\", "/").rstrip("/")
    if not entry:
        return False
    return (
        nodeid == entry
        or nodeid.startswith(entry + "::")
        or nodeid.startswith(entry + "/")
        or nodeid.startswith(entry + "[")
    )


def _apply_readonly_filter(config: pytest.Config, items: list[pytest.Item]) -> None:
    manifest = _readonly_manifest_path(config.getoption("--prod-safe-manifest"))
    if not manifest.exists():
        raise pytest.UsageError(f"只读白名单不存在: {manifest}")
    entries = [
        ln.strip()
        for ln in manifest.read_text(encoding="utf-8").splitlines()
        if ln.strip() and not ln.strip().startswith("#")
    ]
    if not entries:
        raise pytest.UsageError(f"只读白名单为空: {manifest}")

    kept: list[pytest.Item] = []
    dropped: list[pytest.Item] = []
    for item in items:
        if not any(_matches_readonly(item.nodeid, entry) for entry in entries):
            dropped.append(item)
            continue

        # 白名单自身写错时 fail-closed：绝不让写链路或登录态混进只读模式。
        for marker_name in ("mixed", "user_state"):
            if item.get_closest_marker(marker_name):
                raise pytest.UsageError(
                    f"只读白名单包含 {marker_name} 用例，已中止: {item.nodeid}"
                )
        forbidden = [
            name
            for name in item.fixturenames
            if name in READONLY_FORBIDDEN_FIXTURES or name.startswith("logged_")
        ]
        if forbidden:
            raise pytest.UsageError(
                f"只读白名单包含登录态 fixture {forbidden}，已中止: {item.nodeid}"
            )
        kept.append(item)

    if not kept:
        raise pytest.UsageError(f"只读白名单未匹配到任何用例: {manifest}")

    config.hook.pytest_deselected(items=dropped)
    config._zjw_readonly_deselected = len(dropped)
    items[:] = kept


@pytest.hookimpl(trylast=True)
def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """登记缺陷转 xfail(strict) 并挂载用例编号；最后拦截 serial + xdist 混跑。"""
    if config.getoption("--readonly") or settings.readonly:
        _apply_readonly_filter(config, items)

    for item in items:
        kb = item.get_closest_marker("known_bug")
        if not kb:
            continue
        bug = kb.args[0] if kb.args else "UNMAPPED"
        reason = (kb.kwargs.get("reason") or "").strip()
        item.user_properties.append(("bug_id", str(bug)))
        if not item.get_closest_marker("xfail"):
            item.add_marker(
                pytest.mark.xfail(strict=True, reason=f"{bug} {reason}".strip(), run=True)
            )

    numproc = getattr(config.option, "numprocesses", None)
    if numproc not in (None, 0, 1):
        serial_items = [item.nodeid for item in items if item.get_closest_marker("serial")]
        if serial_items:
            raise pytest.UsageError(
                "检测到 serial 用例混入 xdist 并行执行，已中止。"
                "请使用 -m \"not serial\"，或去掉 -n 改为串行。"
                f" 示例: {serial_items[:3]}"
            )

    try:
        from support.case_ids import apply_case_ids

        _, missing = apply_case_ids(items)
        if missing:
            config._zjw_case_id_missing = missing

        smoke_file = Path(__file__).resolve().parent.parent / "config" / "smoke_cases.txt"
        if smoke_file.exists():
            smoke_ids = {
                ln.strip()
                for ln in smoke_file.read_text(encoding="utf-8").splitlines()
                if ln.strip() and not ln.strip().startswith("#")
            }
            for item in items:
                cid = next((v for k, v in item.user_properties if k == "case_id"), None)
                if cid and cid in smoke_ids and not item.get_closest_marker("smoke"):
                    item.add_marker(pytest.mark.smoke)
    except Exception as exc:
        config._zjw_case_id_error = repr(exc)


def pytest_terminal_summary(
    terminalreporter: object,
    exitstatus: int,
    config: pytest.Config,
) -> None:
    """测试结束汇总。"""
    print("\n" + "=" * 60)
    print(f"Allure 结果目录: {settings.reports_dir}/allure-results")
    print(f"截图目录: {settings.screenshots_dir}")
    print(f"日志目录: {settings.logs_dir}")
    if settings.readonly:
        print(
            f"只读模式: 已排除 {getattr(config, '_zjw_readonly_deselected', 0)} 条非白名单用例；"
            "非 GET 请求与登录态 fixture 均被拦截"
        )
    missing = getattr(config, "_zjw_case_id_missing", None)
    if missing:
        preview = "\n  ".join(missing[:10])
        print(f"警告: {len(missing)} 个用例未挂编号，前 10 条:\n  {preview}")
    case_id_error = getattr(config, "_zjw_case_id_error", None)
    if case_id_error:
        print(f"警告: 用例编号挂载异常: {case_id_error}")
    print("=" * 60)
