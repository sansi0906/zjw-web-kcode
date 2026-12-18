# AGENTS / 项目运行与维护约定

## 目标
天津市建筑产业互联网平台 UI 自动化（Playwright + pytest，POM/mixins）。

## 常用命令
- 预检（推荐 CI/本地先跑）：`python scripts/precheck.py`（`--quick` 跳过 compileall）
- YAML 校验：`python scripts/validate_test_data.py`
- 收集测试：`python -m pytest --collect-only -q -p no:rerunfailures`
- 全量运行：`python run_tests.py ...` 或 `python -m pytest`
- xdist 隔离并行（仅无状态子集）：`python -m pytest -n auto -m "not serial"`
- 串行/有状态：`python -m pytest -m serial`（或不加 `-n`）
- 设备/浏览器矩阵（无状态冒烟子集）：`python scripts/matrix_run.py --list` / `--quick` / `--full` / `--matrix web_1366,ipad`（汇总写 `reports/matrix/matrix_*.md|json`）
- 视觉回归：`python -m pytest -m visual --visual`（首次生成基线后跳过，再次运行按 `--visual-threshold` 对比；基线在 `reports/visual/baseline`）
- a11y 基础：`python -m pytest -m a11y`
- 异常/韧性：`python -m pytest tests/web/test_web_resilience.py tests/h5/test_h5_nonfunc.py -k "error or 404"`

## Marker 策略
- `smoke`：核心门禁（含各页继承 `test_page_load` + 关键首页导航/搜索）
- `regression`：回归主集
- `serial`：**必须串行**；当前主要是 `tests/mixed` 的真实账号/DB 有状态链路。**不要**与 xdist 混跑，除非 `-m "not serial"`
- `fonts` / `interaction` / `homepage` / `navigation` / `search` / `h5`：按场景筛选（H5/移动端用例必须标记 `h5`，推荐同时带 `smoke`/`regression`/`navigation`/`search` 等业务 marker）
- `a11y`：可访问性基础检查；`visual`：视觉回归（默认跳过，需 `--visual`）；`matrix`：设备/浏览器矩阵（`scripts/matrix_run.py` 使用）
- `--strict-markers` 已启用；新增 marker 请同步 `pytest.ini`

## 等待策略（硬等待治理）
- 新增/修改代码禁止再写固定 `wait_for_timeout`；优先 `expect` / `wait_for_url` / `wait_for_load_state` / `wait_for_function`，页面稳定统一用 `support.ui.settle`；点击后等接口回填用 `settle_network`。
- 现存固定等待只保留在 `support/ui.py` 的轮询实现、轮播按设计时长验证、管理端“最后兜底”三处；新增请说明理由，不要批量复制。
- 轮询间隔（如翻页后比对列表文本）属于显式轮询循环，不算硬等待兜底。
- 已知破损图白名单：`data/test_data.yaml.ui_quality.default.broken_images.allow_src_substrings`（子串匹配 src）；当前仓库没有独立的 UI 质量模块，相关质量检查在 `tests/web/test_web_quality.py`，新增检查请直接在该用例或 `support/` 中实现。
- 导航完整性断言：导航文本从 `data/test_data.yaml.navigation.home_page.nav_links` 读取（站点配置驱动）；页面组件可显式覆盖预期文本。

## 数据与防漂移
- 集中数据：`data/test_data.yaml`（含 `schema_version`）。易变站点文案使用 `min_visible` / `optional` / `scroll_into_view`。
- 字体检查在 `tests/web/test_web_quality.py::test_font_family`，通过 `PlatformMetrics` 读取 computed style；`data/test_data.yaml.font_tests` 目前仅做结构校验，尚未接入断言，新增页面字体项必须同时补测试。
- UI 质量检查集中在 `tests/web/test_web_quality.py`（控制台、静态资源、字体、DPR 等）；`data/test_data.yaml.ui_quality` 是保留配置，当前没有独立消费模块。新增检查请直接落该测试文件或 `support/`，配置驱动时同步补消费代码。
- `support.test_data.load_test_data()` 启动时做结构校验；CI 以 `scripts/precheck.py` 为准。
- 用例编号：`@case` 用于单条用例；`@case_seq` 的参数化族只允许 **1 个编号（全族共用）或等于参数实例数**，收集期会校验，不再静默回退到最后一个编号。

## 并行/隔离与 H5 规范
- function-scope `page` 为默认隔离路径；`tests/mixed` 的 serial 链路自行管理页面与数据状态。
- H5 用例优先使用 `h5_page` / `h5_*_page` fixture（强制移动端设备仿真）并标记 `@pytest.mark.h5`；`h5` 测试可通过 `-m h5` 单独收集/执行。
- 元素定位需兼容 PC/H5 双套 DOM：优先使用 `support.ui.first_visible()` 或组件封装的可见元素方法，避免 `locator(...).first` 命中隐藏节点；H5 搜索/入口等控件需在可见节点上操作。
- 路由门禁：`BasePage.is_not_found_page()` 提供 404/未找到判定；`tests/web/conftest.py:open_web` 与 `tests/h5/conftest.py:open_h5` 已在 goto 后统一 `pytest.skip`。新增页面打开入口必须复用这两个夹具，或自行调用该方法；路由下线/未上线按“前提不满足”处理，不误报为元素缺陷。
- 站点路由静态校验：`python scripts/check_site_routes.py --strict --require-guard` 校验 `data/site/*.yaml` 是否有页面对象/测试引用并检查 404 保护；已接入 `scripts/precheck.py`。

## 可观测性与报告分层
- Allure：`reports/allure-results/`；`environment.properties` 含环境/浏览器/平台/视口/`xdist_workers`/`marker_expr`。
- 失败附件：截图 + 失败时 URL；字体检查失败使用 pytest 断言信息与截图，不再引用不存在的 `font_diagnostics` 模块。
- 报告/BUG 清单分层（`run_tests.py`）：`failed/broken` 为失败，`skipped` 区分 **已知缺陷(xfail)** 与 **前提/环境跳过**（404 路由未上线、移动端专属、页面不要求导航高亮/映射、无数据/无分页等）。
- 对象分层：`pages/base.py` 的 `BasePage` 管 open/wait_for_load/整页校验，`BaseComponent` 管 root/box/组件校验；`pages/home_page.py` 只做首页聚合。组件不要继承 `BasePage`，组件没有独立 URL。
- 路由可用性矩阵：`python -c "from support.bug_list import generate_route_matrix; generate_route_matrix('reports')"` 生成 `reports/route_availability_matrix.md`；矩阵直接读 `data/site/*.yaml` 的 `route` / `base_path` / `url`，不再扫描 `pages/*_page.py`。
- 产物目录：`reports/`、`reports/screenshots/`、`logs/`。

## 站点实现约定（新增用例需遵循）
- 首页轮播：Web 端无 `<a>` 包裹，点击当前 slide 由前端路由跳转（实测 `/robot`）；自动轮播实测约 5s，阈值由 `data/test_data.yaml.carousel.web.auto_rotate_timeout_ms`（8000）控制；图片未配置链接时用例按前提 `skip`。
- 会展活动：列表 → `/exhibitionActivity/detail/<id>` 为同页路由跳转，由“了解详情”按钮驱动（卡片不可点）；组件按按钮→卡片标题映射断言一致性。
- 登录：为首页弹窗（非 `/login`），账号 + 验证码 + 协议勾选；未勾选协议/空表单由受控组件拦截并提示。注册：`/register`，必填项/协议未满足时“提交注册”禁用。
- H5 菜单：全屏遮罩 `div[class*='top-[48px]']` + 导航列表；遮罩点击可关闭，**Esc 关闭未实现**（`test_h5_menu_escape_close` 按前提 skip）。
- 404：Nuxt 未匹配路由返回 `404 / Page not found: <path> / Go back home`，Web/H5 一致。
- 产业金融：`/finance`，H1 产业金融发展/平台支持企业融资；卡片 `.finance-card`（标题 h3：支持融资/合同融资/农务工支持融资，按钮 查看详情/申请融资）；顶部功能按钮（平台支持企业融资/企业融资/查看全部/申请融资）；悬浮 在线客服/意向填报。

## 修改后验证（最小集）
1. `python -m compileall -q <changed>`
2. 受影响 `python -m pytest --collect-only -q <paths> -p no:rerunfailures`
3. 全量 `python -m pytest --collect-only -q -p no:rerunfailures`（或 `scripts/precheck.py --quick`）
