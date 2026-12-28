# 天津市建筑产业互联网平台 · Web/H5 自动化测试框架

基于 **Playwright + pytest** 的端到端测试仓库，覆盖 Web、H5、混合链路与接口契约。测试对象是真实前端、管理端和 PostgreSQL 数据，不依赖 Mock 页面。

## 目录结构

```text
zjw-web-kcode/
├── config/
│   └── settings.py              # 环境、浏览器、视口、账号、报告配置；ENV_URLS 是环境地址唯一来源
├── pages/
│   ├── base.py                  # BasePage / BaseComponent：open、wait_for_load、root、box、截图
│   ├── home_page.py             # 首页页面聚合：header/banner/floors/footer 等
│   └── components/              # 组件与板块页面对象（导航、楼层、供应大厅、H5 组件等）
├── tests/
│   ├── conftest.py              # 只做装配：注册 fixtures 与 hooks
│   ├── fixtures/
│   │   ├── browser.py           # browser/page/h5_page/desktop_page
│   │   ├── auth.py              # PC/H5/角色登录态
│   │   └── data.py              # factory
│   ├── hooks.py                 # 命令行参数、Allure 环境、用例编号、截图、汇总
│   ├── unit/                    # 纯逻辑单测（case_ids/registry/data_factory/settings/ui/contract/content/bug_list）
│   ├── api/                     # 接口契约与公开边界
│   ├── web/                     # Web 端用例
│   ├── h5/                      # H5 端用例
│   └── mixed/                   # 跨端/跨角色混合链路（需真实账号/DB，本地保留，默认不入公开仓库）
├── support/
│   ├── ui.py                    # settle / settle_network / wait_until / first_visible
│   ├── login.py                 # 登录动作与角色账号
│   ├── login_modal.py           # PC/H5 登录弹窗：入口、输入、同意、提交
│   ├── atomic_io.py             # 登录态原子写
│   ├── test_data.py             # YAML 加载与结构校验
│   ├── report_html.py           # 自定义 HTML 报告渲染
│   ├── allure_report.py         # Allure CLI 编排
│   ├── skip_reason.py           # skip/xfail 分类的共享实现
│   └── bug_list.py              # BUG 清单与路由矩阵
├── data/test_data.yaml          # 页面文案、导航、字体、UI 质量等测试数据
├── scripts/                     # precheck、YAML 校验、矩阵运行、数据导出
├── run_tests.py                 # CLI 入口：清理 → 执行 → 报告 → BUG 清单
├── pytest.ini                   # pytest marker 与默认参数
└── requirements.txt             # 运行依赖；开发工具见 requirements-dev.txt
```

## 快速开始

```bash
pip install -r requirements.txt
pip install -r requirements-dev.txt   # 可选：ruff / pyright / pre-commit
playwright install chromium
copy .env.example .env                # Windows；macOS/Linux 用 cp
```

`.env` 至少确认：

```dotenv
TEST_ENV=test
TEST_BASE_URL=http://<test-host>:3200/
```

环境地址只从 `config/settings.py` 的 `ENV_URLS` 读取，目前支持 `test` 与 `prod`；`TEST_BASE_URL` 可覆盖。`data/test_data.yaml` 不再重复定义环境 URL。

### 账号与敏感配置

- `config/settings.py` 中的账号、密码、数据库口令默认全部为空，真实值只写在本地 `.env`（已被 `.gitignore` 忽略）。
- 角色账号使用 `TEST_ACCOUNT_SUPER_ADMIN`、`TEST_ACCOUNT_OPERATOR`、`TEST_ACCOUNT_ASSOCIATION`、`TEST_ACCOUNT_ENTERPRISE`、`TEST_ACCOUNT_GOV` 等键；未配置时登录会直接报错，不会静默使用错误账号。
- 混合链路账号清单位于 `tests/mixed/test_accounts.json`，该文件与 `tests/mixed/test_*.py` 默认不入库；示例见 `tests/mixed/test_accounts.example.json`。
- 提交前运行 `python scripts/scan_git_leaks.py`，只扫描实际会进入 Git 的文件。

## 常用命令

```bash
# 预检：YAML 校验 + 收集 + 编译
python scripts/precheck.py

# 只做 YAML 结构校验
python scripts/validate_test_data.py

# 全量收集
python -m pytest --collect-only -q -p no:rerunfailures

# 冒烟
python -m pytest -m smoke -q

# 串行/有状态用例
python -m pytest -m serial -q

# 隔离用例并行；有状态用例必须排除
python -m pytest -n auto -m "not serial" -q

# 静态校验站点路由是否有页面对象/测试引用及 404 保护
python scripts/check_site_routes.py --strict --require-guard

# 完整运行并生成 Allure + 自定义 HTML + BUG 清单
python run_tests.py --tester "张三" --remark "回归"

# 只跑某一端，避免每次收集 tests/mixed、tests/api
python run_tests.py --web-only
python run_tests.py --h5-only
python run_tests.py --unit-only

# 站点 YAML 变更后，定位受影响的用例编号和文件
python scripts/yaml_impact.py --files data/site/supply_hall_web.yaml
python scripts/yaml_impact.py --base origin/main --head HEAD
```

## 生产只读回归

生产环境只允许跑 `config/prod_safe_cases.txt` 白名单，禁止整套基线指向生产。`TEST_ENV=prod` 时未启用只读模式，pytest 会直接拒绝启动。

```powershell
$env:TEST_ENV='prod'
$env:TEST_BASE_URL='https://www.tjjzcy.com/'
$env:TEST_API_BASE='https://www.tjjzcy.com/api'
$env:RERUNS='0'
python -m pytest --readonly -q --tb=short
```

`--readonly` 会做三层保护：

- 只收集白名单用例；白名单含 `mixed`、`user_state` 或登录态 fixture 时直接中止。
- 浏览器层只放行 `GET/HEAD/OPTIONS`，其余请求 abort 并记录。
- `requests` 与 `ChainApi` 层拒绝非 GET 请求；登录态 fixture 直接跳过。

生产 API 必须带站点 `/api` 前缀；写成 `https://www.tjjzcy.com` 会被 Nuxt 的 404 页面接住，看起来像“接口未发布”。

生产只读模式只能证明公开页面、入口和公开 GET 接口可用；写链路、权限矩阵、数据一致性仍必须在预发用全量基线验证。

## 设计约定

- **对象分层**：`pages/base.py` 提供 `BasePage`（open/wait_for_load/整页校验）与 `BaseComponent`（root/box/组件校验）；组件不继承页面基类，避免把“挂在页面上的组件”当成有独立 URL 的页面。
- **组件优先、少量页面聚合**：页面能力主要在 `pages/components/*.py`；`pages/home_page.py` 只聚合首页组件，供应大厅、价格信息等继续复用已有 `SupplyLanding/SupplyList/SupplyDetail/PRCPage`。
- **等待优先可观察**：新增代码使用 `settle` / `settle_network` / `expect` / `wait_for_selector` / `wait_for_url`，不再新增固定 `wait_for_timeout`。
- **登录态复用**：session 级 `auth_state_pc`、`auth_state_h5`、`role_auth_state` 只登录一次，按 xdist worker 隔离文件，并通过 `support.atomic_io.save_storage_state` 原子写入。
- **数据与代码分离**：页面文案、导航、字体、UI 质量阈值放 `data/test_data.yaml`；易变项用 `min_visible` / `optional` / `scroll_into_view`。
- **已知缺陷可追踪**：用例上的 `@pytest.mark.known_bug("BUG-xxx")` 自动转 `xfail(strict=True)`，报告中单独统计，不与环境跳过混在一起。
- **报告分层**：`failed/broken` 是失败，`skipped` 区分已知缺陷（xfail）与前提/环境跳过。

## 质量门禁

```bash
ruff check .
pyright
python -m pytest tests/unit -q
python scripts/check_case_id_gate.py
python scripts/check_endpoint_coverage.py
pre-commit run --all-files
```

- `ruff` 覆盖全仓；`pyright` 覆盖 `config/`、`support/`、`pages/`、`tests/unit`、`tests/web`、`tests/h5`。
- 不使用 GitHub Actions：测试环境在内网，GitHub Runner 无法访问，仓库不再提交任何自动触发的 CI 工作流；ruff、pyright、单测、全量 collect、case_id 与覆盖门禁统一走本地 `pre-commit` / 手动预检。
- `check_case_id_gate.py`：存量 717 条技术辅助用例（mixed 链路/unit 自检）未挂编号入 `config/case_id_allowlist.txt`，只拦截新增未挂编号；业务用例表已全部挂编号。维护者用 `--update` 更新基线，不要手工往里加新用例。
- `check_case_coverage.py`：按板块对账用例表与代码 `case_id`；`config/legacy_cases.yaml` 记录已下线/已合并的历史编号，对账时不再计入“未实现”。当前 8 个 active 板块合计未实现 0、孤儿 0；首页 `WEB-053/084/107` 三条“与后台统计一致”已按静态运营配置口径合并（展示校验由 `WEB-052/089` 覆盖，真实供应总数由 `PUB-022` 覆盖），不再保留为缺口。
- `check_endpoint_coverage.py`：以 OpenAPI `/v3/api-docs` 为端点真值，存量 515 个端点入 `config/endpoint_baseline.json`；新增端点必须用 `@pytest.mark.endpoint("GET", "/gw/...")` 声明覆盖。该脚本依赖内网 OpenAPI，放在内网 CI / 发版前执行。`tests/api/test_admin_get_contract.py` 已补齐 59 条后台只读 GET，`tests/api/test_public_gateway_get_contract.py` 已补齐 25 条公开 `/gw` GET，`tests/api/test_detail_get_contract.py` 已补齐 30 条后台/公开详情 GET，`tests/api/test_content_get_contract.py` 已补齐 10 条内容/配置只读 GET，`tests/api/test_content_detail_get_contract.py` 已补齐 6 条内容详情/公开字典 GET，`tests/api/test_resource_get_contract.py` 已补齐 11 条资源列表/详情/字典 GET，`tests/api/test_system_content_get_contract.py` 已补齐 6 条短信日志/字典数据/公开品牌 GET，`tests/api/test_remaining_get_contract.py` 已补齐 13 条类目树/导入台账错误明细/申报记录/金融产品/项目公示/动态 SQL 字典 GET，`tests/api/test_content_semantics.py` 已补齐 31 条分页/筛选/详情同源/切片一致/不存在主键/非法分页语义断言，`tests/api/test_cross_interface.py` 已补齐 4 条后台与公开列表、筛选分组合计的跨接口对账。
- `report_endpoint_coverage.py`：不依赖 OpenAPI 的静态覆盖盘点，扫描测试调用点和 `@pytest.mark.endpoint`，并用 AST 解析 f-string 动态路径；按方法输出基线覆盖率下界。当前 OpenAPI 全量 95.1%（490/515），排除 8 个不可达重复别名后有效覆盖 96.6%（490/507）；GET 97.7%、POST 91.6%、PUT 95.0%、DELETE 88.9%、PATCH 100.0%。`config/unreachable_endpoints.yaml` 记录“菜单不可达且后端为重复别名”的端点，`docs/menu_api_mapping.md` 记录项目发布菜单→页面→接口映射，`docs/menu_api_mapping_full.md` 记录全量菜单/接口/权限审计，避免把遗留 `/project/key/*` 和权限缺口混为一谈。`tests/api/test_cache_monitor_readonly.py` 只读验证缓存 info、按 token 前缀查 Key、按 token Key 读值，不调用任何 DELETE 缓存接口；`tests/api/test_permission_gap_scan.py` 固化岗位管理 5 个端点超管 403（BUG-048）、错误原密码改密不落库，并把 `province-city` 缓存名下划线导致的固定 400101 登记为 BUG-047。`tests/api/test_supply_review_chain.py` 覆盖设备/建材租售的企业新增→协会审核→平台发布→下架→重新发布→更换封面→置顶（仅出售）两段审核状态机，使用字面量端点标记，避免动态 `base_path` 被静态扫描漏计。`tests/api/test_content_conversion_flow.py` 补 FAQ 状态切换、意向企业备注、企业科技创新平台新增/详情、首页待办统计、混凝土综合单价测算、公开申报记录、公开意向登记、定时任务启停与立即执行 9 个端点，全部使用 `AUTOTEST` 临时数据并兜底清理。`tests/api/test_config_write_lifecycle.py` 覆盖热词、弹窗、技术产品、机器人类型、金融产品类型、供应 Banner、示范项目、会展活动 8 类配置的新增→回查→修改→启停→删除全生命周期，数据统一 `AUTOTEST` 前缀并兜底清理；`tests/api/test_write_lifecycle_ext.py` 补设备/建材租售的新增→待审核只读校验→删除、机器人信息新增→修改→启停、FAQ 合法关联新增→修改→删除、定时任务新增→修改→删除、协会新增→修改，并把 FAQ 最小字段打挂列表、机器人删除已存在记录两个已知缺陷固化为 xfail。
- 本轮深度补强：`tests/api/test_truth_consistency.py` 新增公开项目/需求发布态总数、供应按企业范围、公开详情字段脱敏、后台列表/详情与库内记录对账 6 条；`tests/api/test_project_demand_lifecycle.py` 覆盖项目/需求企业新增→协会审核→平台发布→下架→重发→再审核→删除，并把平台角色 `sys_role_menu` 中需求 takeUp 关联 `deleted=1` 导致重发 403 精确登记为 BUG-049；`tests/api/test_project_demand_boundaries.py` 覆盖协会驳回终态、必填字段不落库、跨节点审核/非法下架/非法重发、删除不存在主键、后台分页非法值、企业审核/协会置顶越权 10 条；`tests/web/test_web_admin_smoke.py` 新增超管/平台/协会/企业四角色管理后台核心菜单冒烟，检查路由、首屏渲染、未捕获 JS 异常、`/api/` 5xx 与 console error；`tests/web/test_web_admin_forms.py` 新增 PERM-105~108 四条关键表单跨层链路与 PERM-110 企业信息审核（后台审核通过 → `review_status` 落库 → 官网 `/merchant/detail/{id}` 可见），按“后台表单 → 请求体/接口响应 → 数据库状态 → 官网前台”验证；并新增 PERM-114 新闻资讯后台新增/编辑 → `POST/PUT /news` → `news_info` → 官网 `/industryNews/detail/{id}` 四层联动；新增 PERM-117 新闻列表“启用/置顶”开关 → `PUT /news/enable|top` → 库内状态 → 公开列表消费，以及 PERM-118 必填项与标题/简介长度上限在提交前被前端拦截；`tests/web/test_web_admin_smoke.py` 新增 PERM-115 按 `sys_menu` 全量扫描 59 个页面菜单路由，检查路由生效、非白屏、无未捕获 JS 异常与 `/api/` 5xx；`tests/web/test_web_admin_smoke.py` 新增 PERM-116，超管直开企业/协会基本信息页时断言无未捕获 JS 异常，并把 `reviewList`/`reviewStatus` 空值崩溃登记为 BUG-051（xfail）；`tests/api/test_news_write_lifecycle.py` 新增 API-216 新闻新增、修改、置顶/取消、禁用/启用、删除，并用公开列表验证启停消费；新增 API-217 覆盖缺标题、简介超 200 字、不存在主键修改/删除、非法启用操作、重复启用/取消置顶等边界，确认校验失败不落库；`tests/web/test_web_admin_supply_ops.py` 新增 PERM-109/111/112/113 四条后台供应上下架链路（建材出售、设备出售、建材出租、设备出租），均按“平台下架 → 官网消失 → 企业重新发布 → 库内待审”验证；`tests/web/test_web_admin_forms.py` 新增 PERM-119/120/121 后台保存异常态：用 `page.route` 伪造 `POST /news` 响应，验证业务错误码必弹错提示且不落库（PASS）、HTTP 5xx 必须给提示（BUG-052 xfail，实测 0 条 toast）、请求进行中只能发 1 次提交（BUG-053 xfail，实测 2 次 `POST /news`）、401 登录失效只提示重新登录（BUG-054 xfail，实测同时弹「操作成功」并自动关闭表单）；`tests/api/test_supply_review_chain.py` 新增 API-206，把平台账号点击重新发布被服务层 `UserTypeExtEnum.ENTERPRISE` 校验拒绝（400101）登记为 BUG-050。；`tests/web/test_web_admin_smoke.py` 新增 PERM-123/124/125 跨角色前端路由兜底（企业、协会账号直开 37 个平台专有页面一律落 404、无数据行、无 JS 异常，并以企业自有菜单做对照防“全 404 假通过”）；`tests/web/test_web_admin_forms.py` 新增 PERM-126~130 配置类表单四层联动（热搜词、开屏弹窗、供应大厅轮播图、会展活动、示范项目，均走真实图片上传与真实表单提交，按“表单请求体→接口响应→库内记录→官网 gw 接口消费”四层断言：弹窗新增默认关闭、列表启用后才被官网 position 取到；轮播图官网按 sort 倒序、会展活动按 sort 升序，新数据须落列表首位；示范项目官网只取 status=1 且 keyword 命中）。本轮追加 PERM-131~133 三条产品配置/首页运营表单联动：单位配置与品牌管理按字典 tab 的 key 作为 `type` 落库，新增后 `/unit/list/{type}`、`/brand/list/{type}` 才能在发布侧下拉取到，并反向断言另一 type 的列表不含该记录（防 tab key 串类型）；首页轮播图新增默认 `enabled_status=1`、`jump_type=jump_link`，`/gw/banner-config/list` 按 sort 倒序取启用项，新数据须落首条。三条用例的消费接口需要后台登录态，因同账号后台 UI 登录会挤掉先前 token，统一改为在 UI 操作完成后重新 `api.login()` 再断言，避免 401「还未授权」。`tests/web/test_web_admin_forms.py` 新增 `_select_tab` 辅助：字典 tab 由 `df-tabs` 组件渲染为 `.df-tabs-item`（active class 为 `active`），切换时等一次 `/page` 或 `/tree` 请求并等表格重绘。随后再补 PERM-134/135：类目配置新增一级「类别」时 parentId 必须为空、`level` 由后端按父级计算落为 1、`catType=1` 且普通/高亮图标必填，新增后 `/category/tree/{type}` 递归能找到该节点；标签配置与 `test_tag_crud` 同用 `/tag` 接口，名称前端限 6 字，字体色/背景色落 `tag_info.font_color`/`background_color`，新增后 `/tag/list/{type}` 可取到（标签名改为 `AT+4位` 短名以便同时满足 6 字上限与残留识别）。再补 PERM-136/137：示范企业与智能建造新技术新产品均按“后台新增（默认 `status=1`）→ 请求体/库内记录 → 官网 gw 分页”验证，因官网 `SimpleOut` 不回 `id`，改用名称 + `coverImg` 双字段匹配，并通过 `PUT /{id}/0|1` 启停验证 gw 的 `status=1` 过滤真实生效（停用后 keyword 查不到、重新启用后再次出现）。再补 PERM-138 功能专区配置：一级产业服务必须带「封面图（选中）/（未选中）/移动端封面图」三张图、可选跳转链接，新增默认 `enabled_status=1`，官网 `/gw/industry-service-config/list` 按 sort 升序返回树形结构；用例用 `sort=9999` 让新数据固定落末尾，不挤动前台首屏顺序。再补 PERM-139 常见问题：项目名称是依赖 `/project-case/page` 的必选多选、答案走 wangEditor、附件走非图片上传通道（白名单 pdf/doc/xls/zip，前端 `accept` 会直接拦截 txt，用例改用最小 PDF），新增 `status` 默认 0；官网 `/gw/common-problem/page` 用 `keyWords` 模糊标题能查到，带 `type=1` 时不应返回该条，从参数层面证明状态过滤生效。富文本答案在库内是 URL 编码 HTML（与新闻正文一致，前端展示时解码），断言需先 `unquote`。本轮再补 PERM-140~146 七条：① 企业类型及专业方向（`/project/category`，`type=project` 的一级分类必须带权限范围 roleCode，落库 `level=1`，项目类目树可见；踩坑：字典 tab 后紧跟多选下拉时，上一个 el-select 面板的收起动画会让 `.el-select-dropdown__item` 判为 not stable/not visible，`_select_multi_first` 改为先点弹窗标题收起并等 visible 下拉数为 0 再打开本控件）；② 申报项目管理 + 结果公示（`/project-case` 正文先 URL 编码再提交、库内 `unquote` 断言；`/result-announcement` 保存会先把同项目旧公示置 `deleted=1` 再插入，所以「改为未开启」后 `gw/result-announcement/project/{id}` 直接返回 null，重新开启才恢复；`gw/project-case/pub/page` 只在 `status=2` 时才按 `status=1` + sort 倒序过滤）；③ 申报记录（企业端 `POST /gw/declaration-record` 落 `submit_status='1'` 并带 `company_id`，重复申报把旧记录置 `'0'`；`POST /project-case` 的 `attachment` 是 `List<String>`，传空字符串会 400「请求参数格式错误」）；④ 金融产品类型 + 产品（`/finance-product-type`、`/finance-product-server`，产品必须挂启用类型，gw 类型按 sort 升序、产品按 update_time 倒序且只取 `enabled=1`）；⑤ 计费参数配置零写入校验（泵送高度分界必须递增，非法区间只做前端拦截，`PATCH /cost-billing-param` 一次都不发，用 `count(*)+sum(param_value)+max(update_time)` 指纹确认库内未被改动）；⑥ 价格导入（模板是老式 xls，文件头 `D0CF11E0` 而非 `PK`；伪造工作簿解析后不出现「确认入库」，`cost_material_price` count 不变，关闭弹窗会清掉未确认的悬挂记录）；另把企业端申报记录回显缺陷（`/gw/declaration-record/{projectCaseId}` 无 order by，`last LIMIT 1` 取物理首条，返回已作废的旧申报）登记为 BUG-055 并固化为 strict xfail（PERM-143）。最后补 PERM-147/148 两条建筑机器人：① 机器人类型 + 机器人信息两级依赖（`/robot-type`、`/robot-info`，类型下拉由父页面 `/robot-type/list` 提供、新增类型后必须重进页面刷新；信息表单 6 项必填，视频走同一个 `/sys/file/upload` 但控件 `show-file-list=false`，成功后只在自定义行显示文件名，前端还会异步截首帧写 `videoCover`，所以 `video_cover` 允许为空；**关键契约**：`/robot-info/page` 的 SQL 只 select `id/type_id/name/construction_scene/cover/enabled/create_time`，`productAdvantages`/`videoIntr`/`videoCover` 只在详情接口返回，`typeName` 靠 `Trans` 从 `robot_type` 补；官网 `/api/gw/robot-info/page` 固定带 `enabled=1`，停用后列表立即消失但详情仍按 id 可访问（当前实现不做启用校验）；② 必填与空富文本只做前端拦截（空表单至少 4 条必填提示、富文本清空为 `<p><br></p>` 时抛「请输入产品优势」，全程 0 次 `POST /robot-info`、`robot_info` 行数不变）。踩坑：`_response_matcher` 是 `path.endswith(...)`，开关类用例必须传完整后缀 `/{id}/0`，传前缀 `/robot-info/` 永远匹配不到响应。本轮再补 PERM-149~152 建筑机器人深度四条：① 类型被引用时删除拦截——`RobotTypeServiceImpl.delete` 双校验：先 `count(enabled=0) != size` 抛「包含不存在的删除项」，再 `robotInfoDao` 存在引用抛「包含正在使用的数据」，前端删除按钮同时受 `v-if="!row.enabled"` 与 `v-auth` 控制（必须先停用才出现）；本轮再补 PERM-153~155：① 类型编辑四层联动（后台「编辑」弹窗改类型名称 + 优先级 → `PUT /robot-type/{id}` 请求体 → `robot_type.name/sort` → `/robot-type/list` 与 `/gw/robot-type/list` 换新名 → 官网 PC 类型筛选下拉出现新名；注意 `el-input-number` 提交时 `sort` 是字符串，断言要按数值比；后台 UI 登录会挤掉先前 API token，UI 操作后要重新 `api.login()` 再断言接口）；② 把「优先级不生效」登记为 **BUG-056** 并固化为 strict xfail（PERM-154）：`/robot-type/list` 与 `/gw/robot-type/list` 都没有 order by，返回顺序等于行物理顺序，先建的 sort=9999 仍排在 sort=1 前面，后台配的「优先级」对官网下拉无效；③ 官网机器人详情异常降级（PERM-155）：不存在 id 与「造完再物理删」的 id，PC/H5 详情都只 `console.error`，HTTP 200、不渲染已删数据、不出现 NaN/undefined，H5 详情不设置页面标题（沿用站点标题），断言不能按 PC 的「机器人详情」标题写。② 列表四条件组合筛选（`RobotInfoDao.page` 的 `name` 模糊 `concat`、`typeId` 精确、`enabled` 精确、`createTimeStart/End` 区间，gw 与后台 page 同源）；③ 编辑/详情回显与 `videoCover` 保留（`GET /robot-info/{id}` 全量出参含 productAdvantages/videoIntr/videoCover，`page` 的 SQL 只 select 部分列；编辑走整表回传，未换视频时 `video_cover` 原值保留，库与 gw 详情一致）；④ 官网 PC/H5 列表与详情（PC 卡片走 `openNewWindowExternal` 新窗口、H5 走 `openWindowMobile` 的 `router.push` 同页跳转；名称搜索命中、类型筛选后**必须再点搜索**才发请求，配置下发只改 value 不自动查询；停用后列表与 gw（传 `enabled=1`）都隐藏，但详情直链仍可打开——gw 本身不强制 enabled，是前端固定传参）。踩坑：① 状态字典 `post_status` 的 UI 文案是「正常/停用」而不是「启用」；② 机器人列表搜索栏第四项是「发布时间」不是「发布日期」；③ naive-ui 的 `n-select` 要等 `.n-base-select-menu` 可见后再取 `.n-base-select-option`，直接判选项可见会被面板动画骗过；④ `robot/type` 的 `deleteUrl` 拼出 `/robot-type//{id}` 双斜杠，`_response_matcher` 的 `endswith` 永远匹配不到，必须用 `lambda r: r.request.method == "DELETE" and "robot-type" in r.url`。

- 本轮定向：`tests/web/test_web_admin_forms.py` 全文件 `31 passed, 4 xfailed，254.46s`，含新增 PERM-131~148（PERM-143 为 BUG-055 strict xfail）；数据卫生检查 `unit`/`brand`/`category`/`banner_config`/`tag_info`/`demonstration_enterprise`/`news_technology_product`/`industry_service_config`/`common_problems`/`project_case_info`/`declaration_record`/`result_announcement`/`finance_product_type`/`finance_product_server`/`cost_import_record`/`robot_info`/`robot_type` 共 17 张表的存活自动化残留均为 0（历史遗留的 `deleted=1` 软删记录属正常产物、接口不可见；本轮额外把 12/25 以来积累的 28 条 `AUTOTEST_RT_*` 机器人类型软删行与 1 条机器人信息软删行物理清掉，避免表内垃圾堆积）。
- 前端图片懒加载适配（2026-12-28，`zjw-web` 040878d）：官网新增 `components/AppImage.vue` + `utils/imageQueue.ts` + `utils/imageLoading.ts`，列表图统一改为 `IntersectionObserver`（`rootMargin: 320px`，移动端 `root` 取 `#pageMain.overflow-y-scroll`）触发、全局 **4 并发**队列加载。要点：① `queued` 的卡片图初始 `src` 为空且 `visibility:hidden`，进视口后才排队取图；② 目前真正 `queued` 的是供应大厅落地页 / 搜索页 / 搜索结果页的商品卡与工人卡、`shopCard`/`workerCard`、H5 供应大厅；机器人列表与 AI 工具是「条数 ≥ 8 才 queued」，当前数据量下不触发；首页、建筑金融、支付担保、商户等 `AppImage` 只是非 queued（直接给 `src`，部分带原生 `loading="lazy"`）；③ **踩坑**：`test_web_supply_hall.py::test_cards_images` 原来用跳跃式 `scrollTo(height * 0.3/0.6/1.0)` 触发懒加载，中间卡片永远不进入视口 → `img` 始终无 `src`、`naturalWidth=0`，被 `assert_images_loaded` 误判成「21 张图未加载完成」；已改为新增 `SupplyLanding.lazy_load()` 逐卡 `scroll_into_view_if_needed` 后再断言（`timeout_s=40`），该用例 6.09s 通过。④ 兼容性实测：`tests/h5` 全目录 `189 passed, 17 xfailed`、`tests/web` 图片相关 4 文件（智能建造 / 金融 / 全服务 / 页脚）`126 passed, 1 xfailed`，说明非 queued 的 `AppImage` 与既有 `poll_until` 断言兼容，不需要改动；⑤ 新增的「条数 ≥ 8 才 queued」意味着数据量变化会改变加载行为，后续给机器人 / AI 工具造到 8 条以上时要按逐卡滚动的方式验证；⑥ **背景图也懒加载**：新增 `v-lazy-background` 指令（`utils/imageLoading.ts`），用于首页 `smart-bg`/`policy-bg`、建筑金融 3 处、支付担保 2 处及对应 H5 页，实现是「元素进入视口 → `new Image()` 预载 → 成功后写内联 `background-image`」，所以直接读 `getComputedStyle().backgroundImage` 会读到空串。`tests/web/test_web_policy.py::test_policy_promo` 因此失败（报「左侧宣传图未渲染（既无大图 img，也无背景图）」：新版产业政策宣传图已从 `img` 改成 `div.policy-intro` 的背景图），已改为先 `scroll_into_view_if_needed` 再 `poll_until` 轮询 `_promo_backgrounds()`，`tests/web/test_web_policy.py` 13 passed；⑦ 回归口径：`tests/web` 全目录 `651 passed, 19 xfailed, 1 failed, 4 rerun`（唯一失败即上述 policy_promo，修复后复跑通过；3 条 rerun 是既有偶发：项目驳回编辑、运营后台冒烟、智能建造分页末页禁用）、`tests/h5` 全目录 `189 passed, 17 xfailed`、`tests/api/test_ai_tool_api.py` `14 passed, 2 xfailed`（后端 `gw/ai-tool/list`、`gw/ai-tool/category-counts` 本轮从 ai工具集合入 test 分支，用例无需改动）。
- 本轮定向：`tests/web/test_web_admin_forms.py` 全文件 `37 passed, 5 xfailed，263.15s`（新增 PERM-149~155，PERM-154 为 BUG-056 strict xfail）；`tests/web/test_web_intelligent_construction.py` 全文件 `51 passed, 1 xfailed`。数据卫生检查：`robot_type`/`robot_info` 存活 `AUTOTEST_%` 残留均为 0（本轮把 PERM-149~155 产生的 3 条 `AUTOTEST_RT_*` 软删行物理清掉）；`news_info` 仍有 1 条 12-26 的 `AUTOTEST_NEWS_*` 软删行（接口不可见），待定是否物理清理。
- 本轮定向（5 个「只冒烟」菜单补齐）：`tests/web/test_web_admin_forms.py` 全文件 `42 passed, 10 xfailed，309.40s`，新增 PERM-156~165。① `enterpriseManagement/additionalDataReview`（协会视角）与 `operationService/additionalDataReview`（平台视角）**不是同一页、也不是双入口同源**：前者走 `/enterprise/subjoin/ass-page`（4 列，`v-if reviewStatus==wait_review` 才出现「审核」），后者走 `/enterprise/subjoin/page`（6 列多「所属协会/协会审核时间」，审核按钮无 `v-if`），两路由按角色互斥（协会账号开平台入口、平台账号开协会入口都被踢回首页）；PERM-156 只读断言 ass-page total == 库内 424、前 3 条 `infoType/reviewStatus/enterpriseName` 与库一致、`infoType` 筛选取真子集、不存在企业名 0 条、平台账号访 ass-page 403；② PERM-157 消息通知：`readStatus=-1/0/1` 三档筛选、每条 `notifyObjectId` == 当前 uid、自造 AUTOTEST 消息验 `GET /msg/{id}` 置已读（库内 1 + 幂等）、UI 4 列与「已读」筛选；③ PERM-158 把 `GET /msg/{id}` 缺归属校验（`NotifyMsgServiceImpl.read` 只 `getByIdThrow` 后置已读，不校验 `notify_object_id`）登记 **BUG-057**，协会账号读平台消息实测 200 且改已读；④ PERM-159 意向企业库正常链路：列表筛选取真子集 → 后台「修改状态」01→02（UI 请求体 → `intention_enterprise.status` → 列表状态列）→ 中文备注接口落库并回显；⑤ PERM-160/161/162 边界缺陷三条：备注走路径参数，含 `/` 直接 404 且不落库（**BUG-058**）、备注 300 字超出 `varchar(255)` 被兜底成 500101「系统繁忙」（**BUG-059**）、`status=99` 无字典值域校验仍落库、列表状态列空白（**BUG-060**）；⑥ PERM-163 交易线索：总数与库一致、手机号筛选取真子集、时间区间、无结果 0 条、`limit=1` 分页、UI 6 列；`GET /trade-lead/{id}` 要求 `...:index:info` 而当前**无任何角色被授予该权限**、前端也没有详情入口，按现状契约断言 403（死接口，不计作可用能力）；⑦ PERM-164 协会用户管理三条真链路：后台「添加」走 `POST /association` 直接置 `review_pass` 并建 `sys_org` + `sys_user(type=2)` + 赋协会角色 → 待审协会 UI「审核 → 通过」（`PUT /association/review/{id}` 请求体 → 库内 `review_pass` → 账号 `review_status` 0→1 → 补角色 `2397462900855357440`）→ 驳回必须带备注（缺备注 400101「请填写审核备注」，带备注落 `review_not_pass` 且列表出现「驳回原因/重审」）；⑧ PERM-165 把「审核通过时 contact_phone 无对应 sys_user → NPE 500101」登记 **BUG-061**。踩坑：后端列表是**模糊匹配**，`AUTOTEST_x_1` 会同时命中 `AUTOTEST_x_1R`，`filter(has_text=...).first` 会取到相邻行、点错行的「审核」（本轮真把一条不该审的临时数据审了），新增 `_row_by_first_cell` 按首列**完全相等**定位。数据卫生：本轮 `industry_association`/`intention_enterprise`/`trade_lead`/`notify_msg` 存活 `AUTOTEST%` 残留均为 0。同时定位到积压残留的**唯一来源**：`tests/api/test_write_lifecycle_ext.py` 的 API-176「协会新增-修改」`finally` 只删 `industry_association`，而 `POST /association` 会连带建 `sys_org(id=协会id)` + `sys_user(type=2)` + 协会角色，于是每跑一次留一条 `AUTOTEST_ASSOC_*` 组织（当天 08:22/09:00/10:36/12:10/14:59 各一条）；已把清理改为连带删 `sys_user_role`/`sys_user`/`sys_org`，并把历史积压的 34 条 `AUTOTEST_ASSOC_*` 组织、2 条 1741388 段账号、1 条 `AUTOTEST_协会审核_*` 协会物理清掉（清理前后清单见 `reports/hygiene_cleanup_20261228.log`，清后三张表存活残留均为 0）。遗留观察项：全库仍有 16 条 `sys_user_role` 的 `user_id` 已不存在（历史删账号未删角色）、36 个 `org_id=0/null` 账号，均早于本轮、不影响用例，未擅自处理。本轮全量：`reports/full_after_perm165.log`，`1964 项 / 1823 passed / 141 xfailed / 0 failed / 0 rerun / 2537.65s`（全量口径较上一版 +10 项，新增的 5 条缺陷用例全部按 strict xfail 计）。据此管理后台 61 个页面菜单的覆盖分层收敛为：四层/专项断言 46 个、仅冒烟 15 个（其中 12 个按业务指令停做、3 个是只读监控页），后台 UI 侧已无“只冒烟但可写、可审”的空白菜单。
- 最近全量：`py -3 -m pytest -q`，**1818 passed, 136 xfailed, 4 warnings，2109.14s（35:09），exit 0，0 failed / 0 rerun**（收集 1954 项，口径为新前端懒加载上线后：`zjw-web` 040878d + 本批懒加载适配）。上一轮 1954 项为 `1818 passed, 136 xfailed, 2097.85s（34:57）`，1 rerun 是 `tests/mixed/test_association_gap_chain.py::test_association_manager_basic_info_page`（UI 登录态偶发，复跑即过）；上一轮 1951 项为 `1816 passed, 135 xfailed, 2109.45s（35:09）`，唯一 1 rerun 是 `test_tech_images`「有 1 张技术产品图未加载」的图片下载时序偶发（本批已改为 `poll_until` 轮询全部 `complete && naturalWidth>0` 再判定）；再上一轮 1947 项为 `1812 passed, 135 xfailed, 2026.88s（33:46）`。
- 全量前置自检（重要）：测试机在 `172.16.1.165`，本体三端口 **3200（前端）/ 7400（API）/ 5432（PG）** 必须同时可达。曾出现整机失联（三端口 TCP 均 False、ping 不通，非用例问题，全量跑到 H5 段成片 FAILED/ERROR、结果作废）；随后确认原因是**执行机切到了非内网网络环境**。跑全量前先执行 `Test-NetConnection 172.16.1.165 -Port 3200/7400/5432` 与一次 `/mobile/robot/robotList` 冒烟，避免再跑一次废全量；中途掉线一律作废重跑，不要当成用例回归。上一轮 1945 项为 `1810 passed, 135 xfailed, 2001.90s（33:21）`，0 failed；再上一轮 1938 项为 `1804 passed, 134 xfailed, 1972.57s`，0 failed；上一轮 1929 项为 `1795 passed, 134 xfailed, 1933.79s`，0 failed；更早一轮 1925 项为 `1791 passed, 134 xfailed, 2916.44s, 1 rerun`，唯一失败 `test_tag_crud` 已定性为**用例清理不彻底留下的历史残留**：失败现场 `finally` 只按刚取到的主键删，异常路径下会漏删，累计 3 条 `T\d{5}` 残留后分页断言随机命中旧记录；已改为按名称兜底删除、分页未命中时输出库内快照便于定位，并清掉历史残留，之后单跑两遍与全量均通过。此前新增 PERM-123/124/125（跨角色前端路由兜底）、PERM-126~130（热搜词、开屏弹窗、供应大厅轮播图、会展活动、示范项目共 5 类配置表单四层联动），上一轮 1917 项为 `1786 passed, 131 xfailed, 1807.34s`；更早一轮的 H5 `test_api_limit` 偶发监听时序失败已在用例内加 `expect_request` 兜底，连续两轮全量未复现。此前一轮同口径跑出 1 条 H5 偶发失败（`tests/h5/test_h5_policy_board.py::test_api_limit` 请求监听时序），已在用例内加 `expect_request` 兜底取值并单独复跑通过，本次全量未复现。此前 3 条全量失败（运营头像回退 `default-avatar.png`、企业页脚「进入后台」不弹新窗口、BUG-BAN-07 变 XPASS）已定位为**同账号被接口用例重新登录后旧 token 失效**：`role_auth_state` 原先只按 session 缓存复用 `.auth_operator.json` / `.auth_enterprise.json`，页面拿到失效 token 后退化成默认头像/未登录，导致三条用例只在长跑中失败。修复：角色登录态每次取用都调 `/sys/user/info` 复核 token，失效自动重登；保存 `storage_state` 前等 `maToken`/`user`/`type` 全部落盘；新增 `tests/unit/test_auth_state.py` 防止只含 token 的半成品状态被复用。此前基线：1775 passed, 129 xfailed, 3 failed，exit 1。
- 本地提交前可启用 `pre-commit install`。

## 报告与产物

- Allure 原始结果：`reports/<run_dir>/allure-results/`
- 自定义 HTML：`reports/<run_dir>/custom_report.html`
- BUG 清单：`reports/bugs/bugs_<timestamp>.md`
- 失败截图：`reports/screenshots/<run_dir>/`
- 路由矩阵：`reports/route_availability_matrix.md`（由 `data/site/*.yaml` 的 `route` / `base_path` / `url` 生成）

## 相关文档

- `AGENTS.md`：维护约定、marker、等待策略、站点实现注意事项
- `docs/test_runbook.md`：执行与门禁
- `docs/test_maintenance_guide.md`：用例维护与改造记录
- `data/test_data.yaml`：测试数据与页面配置

