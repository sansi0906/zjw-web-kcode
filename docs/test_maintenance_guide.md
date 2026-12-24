# 测试维护指南

> 适用项目：zjw-web-kcode（天津市建筑产业互联网平台官网，Playwright + Pytest）
> 测试环境：<TEST_BASE_URL>

> 历史说明：本文保留 2026-12 之前的改造记录，部分旧路径（如 `tests/base_page_test.py`、`shared_page`、`scripts/export_test_cases_xlsx.py`）已移除；当前目录与运行方式以 `README.md`、`AGENTS.md` 为准。

---

## 一、快速开始

```bash
# 安装依赖
pip install -r requirements.txt

# 运行全量测试（默认测试环境 + 无头模式）
python -m pytest -q

# 运行单个文件
python -m pytest tests/test_homepage_full.py -v

# 按用例名过滤
python -m pytest -k "font_consistency" -v

# H5 端（390x844）
python -m pytest --platform h5

# 生成 Allure 报告
python run_tests.py --tester "姓名" --remark "备注"

# 跑生产环境（谨慎：会真实操作生产数据）
python run_tests.py --env prod
```

---

## 二、环境配置

### 2.1 环境只有两套（不存在第三套）

| 环境名 | 地址 | 说明 |
|--------|------|------|
| `test` | `http://127.0.0.1:3200/` | 默认本地地址；内网/联调地址通过 `TEST_BASE_URL` 注入 |
| `prod` | `https://www.tjjzcy.com/` | 生产环境 |

环境注册表定义在 `config/settings.py` 的 `ENV_URLS`，是**唯一事实来源**：

```python
ENV_URLS = {
    # 默认本地地址，内网/联调地址请通过 TEST_BASE_URL 或 .env 注入（不要写入仓库）
    "test": "http://127.0.0.1:3200/",
    "prod": "https://www.tjjzcy.com/",
}
```

`TEST_ENV` 传了非法值会**直接报错**（`ValidationError: 未知环境 'xxx'`），
不会静默回落到测试地址。

### 2.2 配置优先级

```
命令行参数  >  环境变量 / .env 文件  >  config/settings.py 默认值
```

所有可覆盖配置项的命令行默认值均为 `None`，含义是「**不覆盖，沿用配置**」。
这是保证 `.env` 真正生效的关键 —— 早期版本 CLI 默认值写死为 `1920`/`false`，
把环境变量的值全部覆盖掉了。

### 2.3 环境变量清单（`.env` / `.env.example`，共 13 项）

| 变量名 | 默认值 | 说明 |
|--------|--------|------|
| `TEST_ENV` | `test` | 选择环境（`test` / `prod`） |
| `TEST_BASE_URL` | 空 | 可选，临时覆盖环境默认地址；留空则用 `ENV_URLS[TEST_ENV]` |
| `BROWSER_HEADLESS` | `true` | 无头模式；`false` 为有头 |
| `BROWSER_SLOW_MO` | `0` | 每个动作额外延迟毫秒数；本地可视化调试可设 `200~500`，CI 建议 `0` |
| `BROWSER_TIMEOUT` | `30000` | 单次操作超时（毫秒） |
| `BROWSER_TYPE` | `chromium` | `chromium` / `firefox` / `webkit` |
| `VIEWPORT_WIDTH` | `1920` | 视口宽 |
| `VIEWPORT_HEIGHT` | `1080` | 视口高 |
| `SCREENSHOT_ON_FAILURE` | `true` | 失败用例是否截图 |
| `RERUNS` | `1` | 失败重试次数 |
| `RERUNS_DELAY` | `2` | 重试间隔（秒） |
| `PARALLEL_WORKERS` | `1` | 并行进程数，`1` 为不并行 |
| `REPORTS_DIR` | `reports` | 报告根目录（相对路径按项目根解析） |
| `LOGS_DIR` | `logs` | 日志目录（相对路径按项目根解析） |
| `PLATFORM` | `web` | `web` / `h5` / `mobile` |
| `DEVICE` | 空 | Playwright 设备名，如 `iPhone 12` |
| `TESTER` / `REMARK` | 空 | 写入 Allure 环境信息 |

截图目录不再单独配置，固定为 `<REPORTS_DIR>/screenshots`。

### 2.4 命令行参数

| 参数 | 说明 |
|------|------|
| `--env test\|prod` | 切换环境 |
| `--test-url URL` | 覆盖测试地址（优先级最高） |
| `--headless` / `--no-headless` | 强制无头 / 有头（覆盖 `BROWSER_HEADLESS`） |
| `--viewport-width` / `--viewport-height` | 覆盖视口 |
| `--platform web\|h5\|mobile` | 切换平台 |
| `--device-name NAME` | Playwright 设备仿真 |
| `--mobile` | 等价 `--platform h5` |
| `--screenshot-all` | 所有用例都截图 |
| `--tester` / `--remark` | 写入 Allure 环境信息 |

`run_tests.py` 额外支持：`--parallel`（并行数）、`--reports-dir`、`--clean-old`、
`--keep-days`、`--no-open`。

> 注意：`--headed` 与 pytest-playwright 内置选项冲突，统一使用 `--no-headless`。

### 2.5 路径解析

`REPORTS_DIR` / `LOGS_DIR` 的相对路径按**项目根目录**解析（`PROJECT_ROOT`），
不受当前工作目录影响。

---

## 三、目录结构

| 路径 | 说明 |
|------|------|
| `pages/` | Page Object 层，每个页面一个类，继承 `BasePage` |
| `tests/` | 测试用例层，功能测试 `test_<页面>.py`，字体一致性 `test_<页面>_fonts.py`，跨页面交互 `test_page_interaction.py` |
| `tests/base_page_test.py` | 通用测试基类，页面级测试类继承后自动获得导航/页脚/悬浮按钮/页面健康度等通用用例 |
| `tests/conftest.py` | fixture 定义（`page`、`shared_page`、各页面对象 fixture） |
| `config/settings.py` | 环境配置（ENV_URLS 环境注册表 + 全部可覆盖项） |
| `docs/` | 测试用例清单、缺陷记录、维护指南 |
| `run_tests.py` | 测试执行 + 报告生成入口 |

---

## 四、编写规范

### 4.1 页面对象（Page Object）

- 所有页面类继承 `BasePage`，公共能力（跳转、滚动、截图、导航点击、断言）一律放基类，**不要在页面类里重复实现**。
- 页面类只保留：**本页独有的选择器常量** + **本页独有的操作方法**。
- 选择器常量统一放在类顶部，使用大写下划线命名（`PAGE_URL`、`SECTION_POLICY`、`VIEW_ALL_BTN`）。
- `open()` 必须返回 `self`，便于链式调用。
- 页面专属的 `open()` 写法：

```python
def open(self) -> "XxxPage":
    base = settings.base_url.rstrip("/")
    self.goto(url=f"{base}{self.PAGE_URL}")
    return self
```

### 4.2 测试用例

- 通用用例（页面加载 / 导航完整性 / 导航高亮 / 在线客服 / 意向填报 / 页脚电话 / 页脚备案 / 横向溢出 / 图片加载）由 `BasePageTest` 继承获得，**不要重复写**。
- 页面专属用例写在页面专属测试类中，用例名以 `test_` 开头，必须有中文 docstring。
- 断言使用 `assert` + 明确的中文失败信息，失败信息要能直接定位问题。
- 每个用例必须能被**单独执行**（不允许依赖前一个用例的页面状态）。

### 4.3 Allure 标签

```python
@allure.feature("页面名")
class TestXxx(BasePageTest):
    @allure.story("业务分组")
    @allure.title("用例标题")
    @allure.severity(allure.severity_level.CRITICAL)  # CRITICAL / NORMAL / MINOR
    def test_xxx(self) -> None:
        ...
```

---

## 五、站点关键事实（踩坑记录）

| 事实 | 说明 |
|------|------|
| 顶部导航容器类名是 `.nav-cneter` | 源码拼写错误（应为 center），选择器必须按此写 |
| 商品条目用 `<article>` 渲染 | 供应大厅商品卡片选择器需包含 `article` |
| 供应大厅分类按钮描述含"智能建造" | 点击"智能建造"会误点分类按钮，必须限定导航区选择器 |
| 首页"查看全部"共 3 个 | href 分别为 `/exhibitionActivity`、`/demandPage`、`/industryNews`，需按 href 精确定位 |
| 微前端配置接口异常 | 控制台必报 `Cannot destructure property 'timestamp'`，属环境缺陷 |
| 页面滚动容器 | 首页滚动发生在 `div.relative.w-full.overflow-y-scroll` 内 |
| 重点项目 / 产业政策筛选激活态 class 拼写错误 | 选中项 class 为 `text[#1653FF]`（缺中括号），浏览器不解析，只能靠 `.active-border` 下划线识别 |
| 供应大厅真正筛选在 `/supplyHall/search` | 首页 `/supplyHall` 上的分类项是跳转入口，不是 in-place 筛选 |
| 产业政策列表结构 | PC / H5 均用 `article` 列表；PC 4 列、H5 单列 |
| 导航栏已移除「云服务」 | `test_nav_completeness` 改为从 `data/test_data.yaml.navigation.home_page.nav_links` 读取预期文本，不再硬编码 |
| H5 `/finance` 重定向到 `/financeProductType` | 移动 UA 下服务端/前端重定向，`FinancePage` 需按 `is_mobile()` + URL 片段区分卡片选择器 |
| 已知破损图白名单 | `data/test_data.yaml.ui_quality.default.broken_images.allow_src_substrings`（子串匹配 src），`BasePage._broken_image_allowlist()` 读取 |

### Playwright 选择器坑

1. **逗号列表不能混用 `text=` 与 CSS 引擎**：
   `"text=400-, text=电话, [class*='phone']"` 恒为 0 个匹配。
   统一写成单个 `text=400-115-0629` 形式。
2. **`.first` 可能命中隐藏元素**：站点同时渲染 PC / 移动端两套页脚与悬浮按钮，
   隐藏的那套在 DOM 中排在前。取元素时用「遍历找第一个可见元素」，不要直接 `.first`。
3. **SVG 元素的 `className` 不是字符串**：JS 里判断 class 前先做
   `typeof raw === 'string' ? raw : (raw && raw.baseVal) || ''`。
4. **SPA 路由跳转不会触发 `load` 事件**：点击导航后要显式等待 URL 变化
   （`wait_for_url_change`），否则断言 URL 会竞态失败。
5. **首页共享 page 会被前一个用例污染**：`home_page_shared` 是 module 级 fixture，
   首页测试类用 autouse fixture 在每个用例前 `goto()` 重置。
6. **页码匹配不要用 `has-text()`**：`has-text('2')` 会同时命中 `12` / `20`，
   分页点击必须逐个比对 `text_content()` 做精确匹配。
7. **`:has-text()` 不能传给 `page.evaluate()`**：它不是合法 CSS 选择器，
   只能用 `locator` 系列 API，或改用 `querySelector` 可识别的选择器。

---

## 六、缺陷处理约定

| 场景 | 处理方式 |
|------|---------|
| 站点真实缺陷 | 用 `pytest.xfail("已知缺陷：具体描述")` 标记，缺陷描述要能直接提给开发 |
| 环境数据问题 | 已知问题关键词从失败判定中剔除，仅对未知问题失败；再 `xfail` 说明 |
| 功能已下线 | 整类加 `@pytest.mark.skip(reason="...")`，文件头注明「已废弃，仅作历史参考」 |
| 用例本身写错 | 修用例，不要用 skip 掩盖 |

**原则**：`xfail` 的用例仍需能捕获"新问题"——已知问题剔除后仍要断言，否则等于没测。

---

## 七、字体一致性测试

详见 `docs/font_consistency_test_cases.md`（62 个用例）。

策略要点：
- 按**视觉分组**做同组比对（标题组 / 描述组 / 标签组 / 统计组），不逐元素写死期望值。
- Tab 类元素因激活态颜色不同，比对时排除 `color`。
- 每个用例至少要求找到 2 个可见元素，避免页面改版后用例空跑。
- PC 与 H5 字号为等比缩放关系，不跨端硬比较，只在端内做组内一致性校验。

---

## 八、当前基线（2026-10-22）

| 指标 | 数值 |
|------|------|
| 用例总数 | 446 |
| 通过 | 393 |
| 失败 | 0 |
| 跳过 | 46 |
| 预期失败（xfail） | 6 |
| 全量耗时 | 约 25 分钟（配置优化前约 38 分钟） |

### 跳过用例分布（均为有意跳过）

| 分类 | 数量 | 原因 |
|------|------|------|
| `test_all_products.py` | 12 | 「全部商品」模块改版下线，文件保留作历史参考 |
| `test_supply_chain_map.py` | 13 | 「产业链地图」页面已下线 |
| `test_supply_hall_page.py` | 2 | 旧版供应大厅的统计卡片 / 分页组件已改版 |
| 移动端手势（首页） | 3 | 仅 H5 端可执行 |
| 供应大厅价格 | 1 | 供应条目未渲染价格元素，属数据现状 |
| 客服 / 意向填报按钮 | 4 | 部分页面未渲染对应悬浮按钮 |

### 预期失败（xfail）用例

| 用例 | 缺陷 |
|------|------|
| `test_no_console_errors` | 微前端配置接口异常导致 `timestamp` 解构报错 |
| `test_no_placeholder_content` | 测试环境残留占位文案 |
| `test_images_alt_text` | 部分内容图片缺少 alt |
| `test_merchant_images_alt` | 商家图片缺少 alt |
| `test_carousel_has_nav_arrows` | 轮播图缺少前后导航箭头 |
| `test_back_to_top_exists` | 首页缺少返回顶部按钮 |

---

## 九、筛选与分页的强断言约定

筛选与分页最容易写出"永真断言"（如 `assert count >= 0`），本项目统一使用以下 API：

### 9.1 筛选

```python
page_obj.assert_filter_effective("房建项目")   # 单项筛选：列表非空 + 切换后内容变化
page_obj.assert_filter_switches_list("房建项目", "市政项目")  # 两项筛选：内容必须不同
```

- `BasePage.apply_filter(label)`：点击筛选项并返回筛选后的列表标题；
  筛选项不存在时直接 `AssertionError`，不会静默跳过。
- `BasePage.get_active_filter_label()`：识别当前选中项，三级判定
  ① `aria-pressed="true"` → ② 子元素 `.active-border` 可见 → ③ 品牌蓝样式
  （文字 `rgb(22, 83, 255)` / 底色 `rgb(228, 241, 255)` / 渐变底 + 白字）。
- `BasePage._prepare_filter(label)`：筛选项不在当前页面时（如供应大厅筛选在搜索页），
  自动调用 `open_filter_source()` 跳到筛选所在页面。子类可覆盖 `open_filter_source()`。

### 9.2 页面类必须登记真实筛选项

```python
FILTER_TABS = {
    "房建项目": ".nav-item:has-text('房建项目')",
    "市政项目": ".nav-item:has-text('市政项目')",
}
```

只登记页面上**确实存在**的筛选项。页面没有筛选时保持 `FILTER_TABS = {}`，
测试用例应直接 `pytest.skip` 而不是写永真断言。

### 9.3 分页

```python
pages = page_obj.get_pagination_pages()      # ['1', '2', '3']
active = page_obj.get_active_pagination_page()  # '1'
page_obj.click_pagination_page("2")           # 精确文本匹配，不会误命中 '12'
```

分页断言必须同时校验 **激活页码变化** 和 **列表内容变化**，两者缺一都可能被"假翻页"骗过。

### 9.4 跨页面交互用例

`tests/test_page_interaction.py` 用 `parametrize` 覆盖 6 个页面的筛选切换与 3 个页面的分页，
新增页面时在 `FILTER_SWITCH_CASES` / `PAGINATION_CASES` 中登记即可。

---

## 十、站点缺陷记录

见 `docs/known_issues.md`（含 6 项站点缺陷 + 7 项测试代码侧已修复问题）。

---

## 十一、首页用例（332 条）的日常维护流程

首页用例的基线、用例表、执行结果三者是分开的，改版时按下面的链路走，不要直接改用例断言：

```text
data/site/home_web.yaml / home_h5.yaml   ← 组件只读事实（唯一基线）
        ↓  tests/{web,h5}/test_*.py 只做断言，编号只写在 @case("WEB-xxx")
testercase/01_测试用例/智建网首页测试用例_Web+H5.xlsx  ← 用例标题/前置/步骤/期望（对外交付物）
        ↓
reports/junit_*.xml  →  scripts/gen_bug_list.py  →  testercase/智建网首页BUG清单.xlsx
```

### 11.1 三条命令

```bash
python scripts/check_case_coverage.py --strict   # 用例表 ↔ 代码 双向对账，必须 332/332
python scripts/audit_tests.py --strict           # 静态审计，ERROR 必须为 0（可作 CI gate）
python scripts/gen_bug_list.py                   # 生成 BUG 清单（先跑全量拿到 junit）
```

### 11.2 文案会变，结构不会：内容漂移的处理约定

站点文案归运营，改一版文案就把回归打红没有意义，所以分成两类断言：

- **结构**（卡片数、条目数、是否可点、跳转落点）→ 硬断言，红就是真缺陷；
- **文案**（标题/描述/条目文字）→ 用 `support/content.py` 的 `assert_text` / `assert_items`，
  会先做空白归一化（`建筑学长 AI` == `建筑学长AI`），不一致时记 `CONTENT-DRIFT` 并 `xfail`，
  同时在 Allure 里附「现网 vs 基线」。

出现 `CONTENT-DRIFT` 的正确处理：确认是运营调整 → 更新对应 `data/site/*.yaml` 基线，重跑即绿；
确认是渲染错误（例如整段文案丢失、出现占位符） → 当缺陷提，不要更新基线把问题盖掉。

> 2026-12-07 实例：PC/H5 智能建造「AI数字工具集」的工具由「天工智审」换成「EVAI 建筑大师」，
> 文案断言直接红。改成结构硬断言 + 文案 xfail 后，同类改动不再阻塞回归。

### 11.3 新增/改版一条用例

1. 只在 `@case("WEB-xxx")` 写编号，编号与用例表首列一致；
2. 新函数名登记到 `support/case_map.py`（一个函数覆盖多条用例时才需要，如 `WEB-004~010`）；
3. 页面读取逻辑放 `pages/components/`，用例层不写 CSS 选择器；
4. 跑 `check_case_coverage.py --strict` + `audit_tests.py --strict` + 该用例文件，三项都过再提交。

### 11.4 全量执行（耗时参考）

```bash
$env:TEST_BASE_URL='http://<test-host>:3200/'
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD='1'     # 本机未装 execnet，不禁用插件会自动加载 xdist 后崩
python -m pytest tests/web -q --junitxml=reports/junit_web.xml   # ≈15 分钟
python -m pytest tests/h5  -q --junitxml=reports/junit_h5.xml    # ≈10 分钟
```

---

## 十二、多板块扩展（boards.yaml 注册表）

首页之外 7 个板块共用同一套框架，靠 `data/site/boards.yaml` 一处注册驱动三条脚本，
新增/下线板块不需要改任何 Python 脚本。

### 12.1 注册表字段

| 字段 | 含义 |
| --- | --- |
| `key` | 数据文件前缀：`data/site/<key>_web.yaml`、`<key>_h5.yaml` |
| `prefix` | 用例编号前缀（SUP/IC/PRC/FIN/POL/ASN/ACH）；首页为 `null`，沿用 WEB-/H5- |
| `status` | `active` 才进审计/对账/BUG 清单；`pending` 仅登记路由与文件名 |
| `web/h5` | `path` 入口路由、`tests` 用例文件或目录、`junit` 报告文件名 |
| `cases` / `sheets` | 板块用例表与 Web/H5 两个 sheet 名 |

### 12.2 编号规则

- 首页：`WEB-001` / `H5-001`（历史沿用，不动）；
- 新板块：`前缀-W-序号` / `前缀-H-序号`，端写进编号，两端不抢号；
- 正则集中在 `support/boards.py: id_regex()`，审计与对账共用，新增前缀只改 `BOARD_PREFIXES`。

### 12.3 新增一个板块的四步

1. `boards.yaml` 加一条，`status` 先写 `pending` 摸底、写完用例改 `active`；
2. 新建 `data/site/<key>_web.yaml` / `<key>_h5.yaml`：路由、区块、字段、基线、`known_issues`（含 `severity` / `priority` / `expect` / `actual` / `decision`）；
3. 新建 `pages/components/<key>.py`（PC 与 H5 各一）只暴露「读事实」的方法；
4. 新建 `tests/web/test_web_<key>.py`、`tests/h5/test_h5_<key>.py`，只写 `@case("PREFIX-W-001")` + 断言。

> 后端数据驱动的板块不要硬断言商品文案。用 `support/contract.py` 的契约断言：
> `assert_count_range` / `assert_price` / `assert_region` / `assert_date` / `assert_changed`（集合必须真变化，防假筛选）/ `assert_empty_state` / `assert_no_overflow` / `assert_images_loaded`。

### 12.4 四条维护命令

```bash
python scripts/gen_supply_hall_cases.py                 # 用例表与代码同源生成（改 CASES 后重跑）
python scripts/update_case_results.py --board supply_hall  # junit 回填「执行结果」列
python scripts/check_case_coverage.py --write --strict   # 用例表 ↔ @case 对账，未实现/孤儿必须为 0
python scripts/audit_tests.py --strict                   # 静态审计（ERROR 必须为 0）
python scripts/gen_bug_list.py --board supply_hall       # 缺陷清单（不传 --board 则全板块）
```

### 12.5 易踩的坑（供应大厅实测）

- `search_input` 是方法不是属性，用例里写 `hall.search_input()`；
- 列表为空时 `商品列表` 区块不存在，`ready()` 改等 `筛选条件`；
- 点击已选中的一级分类会**取消筛选**，默认项只校验状态不重复点击；
- H5 同一区块有重复 DOM（分类 20 个/可见 10 个），取值一律过滤 `is_visible()`；
- 详情页是新标签（PC）与同页（H5），`open_product()` 必须分别处理。

---

## 十三、智能建造（IC）接入实录

### 13.1 页面结构与真实事实（2026-12-07 实测）

- 落地页：hero「智建生态 链通未来」→ 申报区（种子企业/新技术新产品/典型项目案例申报）→ 示范项目 3 卡（376×300）→ 示范企业整图（`_nuxt/section2.webp`，15 个 logo 无独立节点）→ 新技术新产品 6 卡（376×300）→ 智能建造标准列表（4 条/页，共 7 条 2 页）→ footer。
- 路由：落地 `/intelligentConstruction`；企业更多 `/enterpriseProductMoreData`；技术产品更多 `/technologyProductMoreData`；标准详情 `/detail/<id>`。
- 跳转口径：两个「查看全部」与技术产品卡、标准卡都是**新标签**打开；项目卡点击无任何响应（RSK-IC-01）。
- 标准详情正文是 31 张长图（1588×2245），无文本正文，页面高约 46448px。
- H5 与 PC 共用同一套区块组件，按 375 设计稿等比放大到 390（1.0417 倍）：项目卡渲染 250×199，卡片行 `.section-project` 自身是横向滚动容器（799/390）；页面 `scrollWidth=390`，**不存在横向溢出**；H5 不渲染 hero banner（RSK-IC-04）；页面存在同内容隐藏副本（项目卡 6 个、标准卡 8 个，隐藏副本 0×0）。

### 13.2 用例规模与编号

- `IC-W-001~051`（51 条）、`IC-H-001~018`（18 条），合计 69 条，一条用例一个 `@case`，不再用参数化把多条用例挤在一个编号里。
- 原来 `test_project_card_title_tags`（3 个参数）、`test_tech_titles`（6 个参数）会共用编号，导致「用例表 52 条、代码 44 个编号」对不上；已拆成 `test_project_card_1/2/3`、`test_tech_title_1..6`，公共逻辑收敛到 `_check_project_card()` / `_check_tech_title()`。
- 编号一旦对外发布就只追加不复用；确实要重排，必须同步改用例表、yaml `known_issues` 里的 `case:` 列表和 BUG 清单。

### 13.3 组件层的四个关键取数技巧

- 申报区标题节点带前导空格，且图片懒加载：按「包含关键字取最短文本」定位，`scrollIntoView` 后对 `naturalWidth` 做最多 6 次重试。
- 详情页 `ready()` 不能等「首页」出现（面包屑早于正文），要等日期正则 `20\d{2}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}`。
- 详情正文长图必须**分 10 屏逐段滚动**触发懒加载，再等所有 `naturalHeight>1000` 的图 `complete`；只滚到底会漏中间段。
- 正文图过滤不能只看 `naturalWidth>1000`（会把二维码算进去），条件是「宽 ≥1000 且高宽比 >1」。

### 13.4 H5 的三个必坑

- 取值先过滤可见性：`getBoundingClientRect().width>0 && height>0`，再按标题去重，否则 3 张卡会读成 6 张、4 条标准读成 8 条。
- 分页 `.n-pagination-item` 含两个空文本的上一页/下一页按钮，`pages` 必须过滤空文本；点页码用 JS 点可见项，再等激活态切换（`wait_for_function(..., arg=label)`，`arg` 不能传位置参数）。
- 判断移动端布局要**用完整设备仿真**（UA + `isMobile` + `hasTouch` + DSF）。只用 `viewport=390` 会得到桌面 UA 的缩放结果，早期「H5 横向溢出 1200px」的结论就是这么测错的。

### 13.5 四条命令（IC）

```bash
python scripts/gen_intelligent_construction_cases.py        # 用例表同源生成
python scripts/update_case_results.py --board intelligent_construction --h5 reports/junit_ic_h5_4.xml
python scripts/check_case_coverage.py --write --strict      # 69/69，孤儿 0
python scripts/gen_bug_list.py --board intelligent_construction
```

> `check_case_coverage.py` 单板块跑（`--board`）会把其它板块的编号全报成孤儿，这是过滤口径导致的噪音；对账结论以不带 `--board` 的全量为准。

## 十四、产业政策（POL）接入实录

### 14.1 板块事实（2026-12-08 实测）

- 路由 `/industryNews`；**浏览器标题与页面 H1 均为「产业政策」**，产品已确认「产业新闻」是误改，不要按误改版本反向断言。
- 3 个分类 tab 是 `button`（215×56），激活态=渐变底+白字（`color: rgb(255,255,255)`），未激活 `#F2F4F9`；切 tab 是**换数据源**，接口 `/api/gw/news/pub/page?page=1&limit=8&type=policy_dynamics|policy_information|policy_interpretation`。
- 条数：行业动态 8+3=11、政策资讯 7、政策解读 4；H5 `limit=10`（10+1 / 7 / 4）。
- 列表 4 列 `grid-cols-[repeat(4,287px)]`，卡 `article` 287×378，字段顺序固定「标题(h2 两行截断) → 摘要 → 日期」；缩略图显示 263×132、原图 648~1100；整卡覆盖一个 `inset-0 z-10` 的 button。
- 分页是 Naive UI：`.n-pagination-item` 32×32（另有两个空文本上/下页按钮），含 `.n-pagination-quick-jumper` 跳转框。
- 详情 `/industryNews/detail/<id>`：**PC 新标签打开、H5 同页跳转**；浏览器标题=新闻标题，标题是 26px（H5 20.8px）DIV 无 h1；面包屑「首页 > 产业政策 > 当前页面」；PC 正文 11 段 1737 字、有发布时间与来源；H5 正文在内部滚动容器 `h-[calc(100vh-48px)] overflow-y-scroll`（h614/scroller5715），body 不滚动，且**不展示发布时间**。

### 14.2 规模与编号

- `POL-W-001~040`（40 条）、`POL-H-001~022`（22 条），合计 62 条；三份 xlsx：`智建网产业政策测试用例_Web+H5.xlsx`、`智建网产业政策BUG清单.xlsx`、`产业政策用例覆盖与映射.xlsx`。
- 连跑 3 轮结果一致：`60 passed, 2 xfailed`（PC 39 passed/1 xfail、H5 21 passed/1 xfail）。

### 14.3 这次踩到的 5 个坑（都已修）

1. **面包屑取错容器**：`body.innerText` 按「首页」找行号会命中顶部导航，必须锚定「当前页面」再取最短匹配容器。
2. **分页偶发未挂载**：切 tab 后立刻点页码会丢，`click_page` 要先 `wait_for_selector(".n-pagination-item")`，并同时校验「列表内容变化 + 激活态」才返回，最多重试 3 次。
3. **第 2 页缩略图读成 0**：懒加载，断言前需 `scrollTo(0,600)` 再等 `complete && naturalWidth>0`。
4. **卡片点击误判「无响应」**：点 `h2`/`img` 会被 `inset-0` 覆盖按钮拦截，必须点 `article` 内的 `button`；PC 走新标签（`expect_page`），H5 同页（等 URL 出现 `/detail/`）。
5. **H5 详情正文高度**：`document.body.scrollHeight` 恒 664，不能按页高判正文完整，要读内部滚动容器的 `scrollHeight > clientHeight`。

### 14.4 已登记风险

- `RSK-POL-01`：行业动态前 4 条、政策资讯前 2 条为占位脏数据（`这是标题…`、`2222222/11111`、`测试新增`），`POL-W-029` / `POL-H-014` 以 `xfail(strict)` 记录现状。
- `RSK-POL-02`：详情页标题非 h1（26px/20.8px DIV）、H5 详情缺发布时间，`POL-W-039` / `POL-H-020` 记录。

### 14.5 四条命令（POL）

```bash
python scripts/gen_policy_cases.py
python scripts/update_case_results.py --board policy --web reports/junit_pol_1.xml --h5 reports/junit_pol_1.xml
python scripts/check_case_coverage.py --write --strict      # 62/62，孤儿 0
python scripts/gen_bug_list.py --board policy
```

## 第十五章 产业协会（ASN）接入实录

- 路由：`/industryAssociation`；子页 `/industryAssociation/moreData`；无 h1，浏览器标题为平台名
- 用例：Web 30（ASN-W-001~030，1 条 xfail：BUG-ASN-02）、H5 16（ASN-H-001~016，1 条 xfail：BUG-ASN-02 空态）
- 已登记：BUG-ASN-02 搜索无结果无空态（PC：ASN-W-029；H5：ASN-H-016；原 ASN-H-014 只测命中，已补空态）；RSK-ASN-01 协会卡不可点、双端 placeholder 不一致；BUG-ASN-01「协会入驻」经复核为原生 `.click()` 误判，真实点击弹出入驻表单，已撤销
- 实测差异（H5 与 PC 不同，故 yaml 分端维护）：动态条数 3→H5 2；协会卡高 440→H5 208~324（简介长短不一，改成区间）；logo 80→H5 48；正文滚动容器 H5 body 高度随视口（用 innerHeight+40 判）
- 复用要点：`gen_industry_association_cases.py` 照 `gen_policy_cases.py` 骨架改 ROWS 即可；覆盖对账需先把 `boards.yaml` 的 `status` 置 `active`，否则该板块编号全被报孤儿
## 第十六章 成果转化（ACH）接入实录

- 路由：`/achievementTransformation`；无 h1，标题区是 section0 图片 1920×332（H5 390×196）
- 用例：Web 36（ACH-W-001~036）、H5 16（ACH-H-001~016），双端 52 条全部通过
- 结构：`科技创新成果` 双 tab（课题/成果，PC 108×40、H5 195×29，激活色 #1653FF）；课题 7 条、成果 12 条（PC 274×322 卡片 4 列，H5 160×92 文本块 2/行）；`科技创新人才队伍` PC 6 卡 370×348（3 列 2 行）、H5 6 卡 250×229（同一 top 横排 + 5 个 25×25 箭头）
- 已登记风险：RSK-ACH-01 课题/成果/人才卡全部不可点（cursor:auto、无 button/a），无详情或对接入口
- 踩坑：H5 同组件渲染 0 宽隐藏副本，条目必须 `w>0` 过滤；H5 tab 文案存在隐藏副本，`get_by_text(...).last` 会命中不可见元素，改用 JS 按「可见宽高」点击；人才卡不是 `.n-card`，需按尺寸 370×348 / 250×229 扫描 div 并按 (x,top) 去重
## 第十七章 全量串跑与旧用例清理

- 已删除 `tests\` 根目录 43 个无编号旧用例（`test_homepage_*.py` / `test_supply_hall.py` / `base_page_test.py` 等），保留 `conftest.py` / `__init__.py`；`tests/web`、`tests/h5` 下文件均带 `@case` 编号，全部保留
- 全量命令：`pytest tests/web tests/h5`（778 条，单进程约 38 分钟）
- 串跑暴露的时序问题：`tests/h5/test_h5_supply.py` 的三个品类标签跳转（H5-024/025/026）原来固定 `wait_for_timeout(2800)`，全量串跑时首页楼层未挂载即点击 → URL 停在 `/`。已改为 `_click_tag()`：先等按钮 visible，再 `wait_for_url("**/supplyHall/search**")`，最多重试 3 次；单文件与全量均通过
- 结论：全量 0 failed；xfail 为已登记缺陷，skipped 为需企业账号/真机的场景

## 第十八章 框架加固（2026-12-08）

本章记录一次「代码层加固」改造：目标不是加用例，而是让用例可信、跑得快、改版好维护。

### 18.1 用例编号 1:1（删除 case_map）

- 背景：`support/case_map.py` 用「函数名 → 编号」的顺序映射补齐参数化族，静态扫描把映射也当「已实现」，导致覆盖检查虚高。
- 发现：删除映射后暴露出 **35 条幽灵用例**（WEB-174~188、190~209），用例表写着「已实现」，实际代码在被删的旧文件里。
- 改造：
  - 新增 `@case_seq([...])`（`support/case_ids.py`），按 parametrize 实例序号对齐编号；
  - 收集期 `apply_case_ids()` 统一挂 `case_id` 到 allure 标签与 junit 属性，支持三种来源：`@case` / `@case_seq` / 参数内 `case_id`；
  - 删除 `case_map.py` 与扫描里的映射分支，扫描窗口 12→20 行（容纳多行编号列表）。
- 结果：**778 个唯一编号 = 778 条用例表记录 = 0 未实现 = 0 孤儿**；执行项 820（参数化族一条用例多视口/多品类属正常）。
- 教训：覆盖检查必须只看「真实执行项」，声明式映射会自我证明，等于没检查。

### 18.2 幽灵用例补齐（WEB-174~209）

- 新文件 `tests/web/test_web_floor_nav.py`：显示条件 / 定位布局 / 内容与滚动联动 / 点击 / TOP / 键盘可达 / 缩放 / 双屏 / 响应式断点。
- 口径全部来自实测：
  - display 断点：CSS 宽 ≤1759 隐藏、≥1760 显示（与物理屏幕数量无关）；
  - 几何：x = max(16, (W-1440)/2 - 200)、y = (H-326)/2、尺寸 112×326；
  - 内容容器 `.home-rail` 固定 1440 居中，1280/1366 出现横向滚动、≥1440 无；
  - 滚动联动：区块顶到视口上方约 64px 时选中对应入口，回顶恢复「供需对接」。
- 视口矩阵改为读 `data/site/home_web.yaml` 的 `floor_nav.viewports_shown / viewports_hidden`，改断点或加屏幕只改 yaml。
- 组件 `FloorNav` 改为从注册表读断点/尺寸/入口文案（缺省回落类常量），避免用例与组件各写一套魔法数字。

### 18.3 已登记缺陷结构化（known_bug）

- 46 处裸 `xfail(strict=True, reason="BUG-xxx ...")` 迁移为 `@pytest.mark.known_bug("BUG-xxx", reason="...")`；
- 收集期自动转 `xfail(strict)`，并把 `bug_id` 写入 junit 属性；
- HTML 报告按缺陷编号聚合受影响用例，研发修复后按编号摘标记；忘摘会 XPASS 失败提醒；
- 坑：迁移脚本用 `[^)]*` 截断，遇到 reason 内含半角括号（`env(safe-area-inset-bottom)`）会把后半句漏在引号外，需人工复核（已修 `test_h5_nonfunc.py`）。

### 18.4 等待与点击统一（support/ui.py）

- `settle(page)`：DOM 就绪 + 字体 + 两帧渲染 + 布局尺寸连续两次一致；
- `wait_until(predicate)`：条件轮询替代固定 sleep；
- `click_until(page, locator, success)`：点一次不生效则重试，统一重试口径；
- `first_visible(page, selector)`：过滤 0 宽隐藏副本（H5 双份 DOM 专用）；
- 已改造：H5 品类标签跳转（`_click_tag`）、产业政策分页（`click_page`，失败由「静默通过」改为抛错）、楼层导航滚动联动。

### 18.5 并行与登录态复用

- 登录改为会话级 `storage_state`：`auth_state_pc` / `auth_state_h5` 各登录一次，全批复用；每个 xdist worker 用独立文件（`reports/.auth_pc.gw0.json`）避免并发写坏。
- 并行需 `execnet`（已加入 requirements），命令：
  `pytest tests -p xdist.plugin -n 4 ...`；
- 实测：冒烟 23 条 38s → 14.5s；全量串行约 38 分钟，并行约 12~15 分钟。

### 18.6 冒烟/全量分级

- `config/smoke_cases.txt` 维护 22 条核心链路编号，收集期按编号自动打 `smoke` 标记；
- 冒烟 23 个执行项 38 秒跑完，适合提交前与每次部署；
- 调冒烟只改清单，不动代码。

### 18.7 接口契约层（tests/api）

- 6 条 `@pytest.mark.aux` 契约用例，直接打首屏真实接口：
  资讯分页 `/api/gw/news/pub/page`、招投标 `/api/gw/invitation-pitch/page`、品类树 `/api/gw/category/tree`、首页楼层 `/api/gw/home-floor/list`、Banner `/api/gw/banner-config/list`，外加「超末页返回空列表」边界。
- 口径：HTTP 200 + JSON + `code=0` + 分页结构（`total` + 列表容器 `list`/`data` 两种）+ 渲染必需字段。
- 价值：把「数据对不对」从 UI 断言剥离，字段缺失在接口层秒级暴露。

### 18.8 测试数据工厂

- `support/data_factory.py`：唯一文案 `自动化测试-<品类>-<批次>-<序号>`，后台可按前缀检索清理；
- fixture `factory`；已在 WEB-041 真实提交用例接入，造数记录贴到报告。

### 18.9 定位规范与报告

- `docs/locator_policy.md`：定位优先级 testid > 语义 > 结构类名 > 文案精确匹配，尺寸只用于断言不用于定位；
- `support/ui.by_testid()` 支持「有 testid 用 testid，没有回退 CSS」，前端可渐进补属性；
- `scripts/report_html.py`：junit → HTML（总览 / 失败明细 / 缺陷→用例映射 / 板块统计），无外部依赖；
- `scripts/audit_case_ids.py`：收集期审计缺编号、重复编号、疑似未对齐，`aux` 用例自动跳过；
- 执行手册见 `docs/test_runbook.md`。

### 18.10 结论与遗留

- 门禁：`audit_case_ids` 0 缺编号 + `check_case_coverage --strict` 0 未实现/0 孤儿 + `-m smoke` 全通过。
- 遗留：`WEB-128` / `WEB-139` 一条用例覆盖 8 张金融卡（8 个执行项共享编号），属既定设计；如需逐卡追溯，再拆编号。
- 遗留：H5 触摸/键盘类场景仍是模拟设备，真机矩阵（Appium/CDP 真机）未接入。

## 第十九章 当前基线（2026-12-09 手工复核后）

| 指标 | 数值 |
|---|---|
| 执行项 | 830 |
| 通过 | 790 |
| 失败 | 0 |
| 跳过 | 10 |
| 预期失败（xfail） | 30 |
| 源表 | 47 条（缺陷 19 / 风险 28） |
| 工单 | 47 份 |

- 全量命令仍为 `pytest tests -p xdist.plugin -n 2 --dist loadfile`，稳定并发是 **2**；4 worker 会触发测试站 5xx 与页面加载抖动，不作为基线。
- 单次干净全量 20 分 19 秒：`reports/junit_full10_clean.xml`；交付副本 `reports/junit_full10_final.xml`，报告 `reports/report.html`。
- 资源补测：Edge 14/14 通过（`reports/edge_smoke.md`）；真机 20/20 有渲染、0 空白（`reports/real_device_smoke.md`）。
- 复核前 `reports/junit_full9.xml`（780/10/39）与旧 `report.html` 仅作历史基线，不再用于交付。
- `BUG-ASN-02` 由 PC 单端修正为 PC + H5 双端，H5 覆盖缺口用 `ASN-H-016` 补齐。

