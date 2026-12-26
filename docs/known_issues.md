# 测试环境缺陷清单

> 采集环境：`<TEST_BASE_URL>`（dev）
> 采集方式：Playwright 全站采集（首页 / 供应大厅 / 供应大厅搜索页 / 智能建造 / 重点项目 / 产业政策 / 产业新闻 / 产业协会 / 成果转化 / 云服务 / 产业需求）
> 采集日期：2026-10-22
>
> 历史记录：文中部分旧用例路径（如 `tests/base_page_test.py`）和旧基类方法已随框架重构移除；当前实现以 `README.md`、`AGENTS.md` 与 `pages/base.py` 为准。

本清单记录**被测站点（前端）**在测试环境存在的问题。自动化用例对已知缺陷采用 `pytest.xfail` 标注，
待站点修复后用例会自动恢复为 PASSED，无需改测试代码。

---

## DEF-001 微信分享配置读取 timestamp 报错（阻塞级）

| 项 | 内容 |
|---|---|
| 严重级别 | 严重（阻断级，全站复现） |
| 影响范围 | 全部 11 个页面均复现 |
| 复现步骤 | 打开任意页面 → 等待页面加载完成 → 查看浏览器控制台 |
| 实际结果 | `微信分享配置失败: TypeError: Cannot destructure property 'timestamp' of '(intermediate value)' as it is undefined.`<br>`at Object.config (/_nuxt/entry.3189a29e.js:34:49813)` |
| 期望结果 | 微信分享配置读取时应有兜底判断，读取不到配置不应抛出未捕获异常 |
| 初步定位 | 分享配置接口返回体中缺少 `timestamp` 字段，前端直接解构导致异常；或接口未按非 200 状态返回，被当作成功处理 |
| 用例处理 | `tests/test_homepage_full.py::TestHomePage::test_no_console_errors` — 已知错误 `xfail`，出现新的未知错误仍然 FAIL |
| 建议 | ① 接口未返回时增加空值兜底；② 补充 `timestamp` 字段；③ 前端对分享能力做降级（失败时静默跳过） |

---

## DEF-002 测试数据残留占位内容

| 项 | 内容 |
|---|---|
| 严重级别 | 一般（数据质量） |
| 影响范围 | 产业新闻、成果转化、产业协会等模块的列表数据 |
| 实际结果 | 列表中出现如下占位文本：<br>• 产业新闻：`这是标题这是标题这是标题…`、`饿飞飞飞我分为`、`成为成为分为访问为访问…`、`测试新增`<br>• 产业新闻简介：`时代大厦是的是的是多少打撒`<br>• 产业协会：`泥嚎哇` |
| 期望结果 | 正式环境不应出现无意义占位文本 |
| 用例处理 | `tests/test_homepage_full.py::TestHomePage::test_no_placeholder_content` — 已知占位词 `xfail`，新增未知占位词仍 FAIL |
| 建议 | 清理演示/压测数据，或按环境隔离测试库数据 |

---

## DEF-003 图片缺少 alt 属性（无障碍）

| 项 | 内容 |
|---|---|
| 严重级别 | 轻微（无障碍 / SEO） |
| 影响范围 | 全站 | 
| 实际结果 | 首页 86 张图片中 77 张无 `alt`；供应大厅 85 张中 32 张无 `alt`；重点项目 19 张中 18 张无 `alt`；产业政策 10 张中 9 张无 `alt`；云服务 14 张中 13 张无 `alt`；成果转化 14 张中 13 张无 `alt`；产业需求 18 张中 17 张无 `alt`；智能建造 22 张中 21 张无 `alt`；产业新闻 13 张中 4 张无 `alt`；产业协会 17 张中 6 张无 `alt`；供应大厅搜索页 41 张中 10 张无 `alt` |
| 期望结果 | 装饰性图片使用 `alt=""`，语义图片应有描述性 `alt` |
| 用例处理 | 测试环境按 `accept_exceeded_on_envs: [test]` 接受缺失（附清单不 xfail），生产环境仍按阈值强制；`tests/test_a11y_basic.py::test_home_images_alt` 复用同一配置 |
| 建议 | 前端模板补齐 `alt` 属性，装饰图统一 `alt=""` |

---

## DEF-004 存在无可访问名称的表单控件

| 项 | 内容 |
|---|---|
| 严重级别 | 轻微（无障碍） |
| 影响范围 | 供应大厅搜索页、智能建造、重点项目、产业政策、产业新闻、产业需求 |
| 实际结果 | 各存在 1 个 `<input>`，无 `id`+`label[for]` 关联、无 `aria-label`、无 `placeholder`、无 `title` |
| 期望结果 | 表单控件应有可访问名称 |
| 用例处理 | `tests/test_a11y_basic.py::test_home_inputs_labelled` / `test_supply_hall_search_labelled` 检查可见输入是否具备 `aria-label`/`placeholder`/`label`；缺失时失败并输出控件 HTML |
| 建议 | 为搜索框 / 隐藏分页输入框补充 `aria-label` 或 `title` |

---

## DEF-005 重点项目 / 产业政策 导航激活态 class 拼写错误（次要）

| 项 | 内容 |
|---|---|
| 严重级别 | 轻微（样式实现瑕疵） |
| 影响范围 | 重点项目、产业政策 |
| 实际结果 | 选中项 class 为 `text[#1653FF]`（缺少中括号），非标准 Tailwind 语法，浏览器不会解析，因此选中项文字颜色与未选中项一致（均为 `rgb(51, 51, 51)`），仅靠子元素 `.active-border`（下划线）区分 |
| 期望结果 | 应为 `text-[#1653FF]`，选中项文字高亮为品牌蓝 |
| 用例处理 | `tests/base_page_test.py::BasePageTest::test_no_horizontal_overflow` 等不受影响；筛选选中态通过 `.active-border` 可见性识别，已在 `BasePage.get_active_filter_label()` 中兼容 |
| 建议 | 修正 class 拼写为 `text-[#1653FF]`，同步检查其他页面是否存在同类写法 |

---

## DEF-006 产业新闻 / 产业政策 / 成果转化 存在无意义文案

| 项 | 内容 |
|---|---|
| 严重级别 | 一般（数据质量） |
| 影响范围 | 产业新闻、成果转化 |
| 实际结果 | 产业新闻列表含 `饿飞飞飞我分为`、`成为成为分为访问为访问…`；成果转化列表首条为 `复杂环境下适应性深基坑智能建造技术的研发` 的重复占位 |
| 期望结果 | 列表内容为真实业务数据 |
| 用例处理 | 见 DEF-002 |
| 建议 | 与 DEF-002 一并处理 |

---

## DEF-007 H5 菜单不支持 Esc 关闭（次要）

| 项 | 内容 |
|---|---|
| 严重级别 | 轻微（交互一致性） |
| 影响范围 | H5 首页/二级页的注册旁菜单（全屏遮罩 + 导航列表） |
| 实际结果 | 点击遮罩可关闭菜单；按 `Esc` 无响应，菜单保持展开 |
| 期望结果 | 与桌面端一致，支持 Esc 关闭 |
| 用例处理 | `tests/test_homepage_h5_smoke.py::test_h5_menu_escape_close` — 未实现时按前提 `skip` 并记录，不误报为失败 |
| 建议 | 菜单组件补充 `keydown(Escape)` 监听 |

---

## DEF-008 会展活动详情为同页路由且无独立列表页导航（提示）

| 项 | 内容 |
|---|---|
| 严重级别 | 提示（非缺陷） |
| 影响范围 | `/exhibitionActivity` 列表 → `/exhibitionActivity/detail/<id>` |
| 实际结果 | 列表卡片由“了解详情”按钮驱动同页路由跳转，卡片本身不可点；列表页顶部无独立面包屑入口 |
| 期望结果 | 记录为站点实现约定，便于用例稳定断言 |
| 用例处理 | `pages/exhibition_page.py` + `tests/test_exhibition.py` 按“按钮驱动 + 同页 URL 变化”断言 |
| 建议 | 如需提升可用性，可让整卡可点并补充面包屑 |

---

## DEF-009 首页语义化/可访问名称缺失（无障碍）

| 项 | 内容 |
|---|---|
| 严重级别 | 轻微（无障碍 / SEO） |
| 影响范围 | 首页 |
| 实际结果 | 首页未使用 `h1/h2/h3` 标题标签；部分可操作区域为 `div/span` 而非 `button`，无可访问名称 |
| 期望结果 | 使用语义化标题层级与可聚焦控件 |
| 用例处理 | `tests/test_a11y_basic.py` — 标题层级缺失按已知实现 `skip`（附计数），无名称控件占比超阈值才失败 |
| 建议 | 逐步替换为语义化标签，并补充 `aria-label` |

---

## DEF-010 产业政策 H5 浏览器标题与详情面包屑仍为「产业新闻」（文案 / SEO）

| 项 | 内容 |
|---|---|
| 严重级别 | 轻微（文案一致性 / SEO） |
| 影响范围 | H5 产业政策列表页、H5 产业政策详情页 |
| 实际结果 | H5 列表页 `<title>` 为「产业新闻」；H5 详情页面包屑为「首页 > 产业新闻 > 当前页面」；H5 页面 H1 已是「产业政策」，PC 端标题与面包屑也已是「产业政策」 |
| 期望结果 | 产品确认「产业新闻」为误改，H5 标题与面包屑应统一为「产业政策」 |
| 用例处理 | `POL-H-001`、`POL-H-020` 已挂 `known_bug("DEF-010")`；前端改为「产业政策」后用例会 XPASS，需摘标记 |
| 证据 | 2026-12-24 测试环境与生产环境 `/industryNews` 均复现 |

---

## BUG-049 平台账号重新发布已下架需求返回 403

| 项 | 内容 |
|---|---|
| 严重级别 | 一般（功能不可用） |
| 影响范围 | 管理后台“需求发布”列表 → 已下架数据 → 上架；平台运营角色 |
| 复现步骤 | 企业新增需求 → 协会审核通过 → 平台审核发布 → 平台下架 → 平台点击“上架” |
| 实际结果 | `PUT /demand-release/republish/{id}` 返回 403“没有权限, 禁止访问”；同一平台账号下架 `takeDown` 正常，超管重新发布正常 |
| 期望结果 | 平台账号既然已绑定 `requirementRelease:requirementReleaseList:index:takeUp` 且菜单显示“上架”，应能重新发布 |
| 根因 | 平台角色 `2328507242854621184` 与需求上架菜单 `2329854215373332480`（`requirementRelease:requirementReleaseList:index:takeUp`）在 `sys_role_menu` 中的关联行 `deleted=1`（两条均被软删），运行时 `@PreAuthorize` 取不到该 authority；同角色 `takeDown` 关联为 `deleted=0`，所以下架正常、上架 403。超管不受菜单鉴权限制，故可成功。修复应在角色授权数据侧恢复 `deleted=0`，无需改接口代码 |
| 用例处理 | `tests/api/test_project_demand_lifecycle.py::test_demand_republish_platform_permission`（API-205）已挂 `known_bug("BUG-049")`；修复后 XPASS，需摘标记 |
| 证据 | 2026-12-25 测试环境复现；`sys_role_menu` 两条关联均 `deleted=1`；同链路超管 `republish` 返回 `code=0` |

---

## BUG-050 管理后台建材出售平台账号可点“重新发布”但接口 400101

| 项 | 内容 |
|---|---|
| 严重级别 | 一般（前后端权限不一致，操作必失败） |
| 影响范围 | 管理后台“建材出售”列表 → 已下架数据 → 重新发布；平台运营角色。设备出售/出租、建材出租共用同一服务层校验，风险一致 |
| 复现步骤 | 企业新增建材出售 → 协会审核通过 → 平台发布 → 平台下架 → 平台点击“重新发布” |
| 实际结果 | 按钮可见可点，`PUT /material-sale/{ids}/republish` 返回 HTTP 200 + `code=400101`“当前暂无重新发布权限” |
| 期望结果 | 既然前端按 `takeUp` 权限展示按钮、平台角色该权限为 `deleted=0`，平台点击应能重新发布；或后端明确不允许时前端不应展示按钮 |
| 根因 | `MaterialController.republish` 的 `@PreAuthorize` 用 `buildingMaterialsSale:index:edit`，平台角色该权限为 `deleted=0`，能进入 Controller；但 `MaterialServiceImpl.republish` 第 174 行强制 `SecurityUser.getUser().getType() == UserTypeExtEnum.ENTERPRISE`，平台 `type=1` 被拒。另前端按钮用 `takeUp`，与 Controller 的 `edit` 权限码也不一致 |
| 用例处理 | 后台 UI `PERM-109` 的平台下架链路正常，重新发布改由企业账号完成；平台被拒由 `tests/api/test_supply_review_chain.py::test_material_sale_platform_republish_rejected`（API-206）挂 `known_bug("BUG-050")` 固化，修复后 XPASS 需摘标记 |
| 证据 | 2026-12-26 测试环境复现；企业账号同接口可成功，平台账号固定 400101 |

---

## BUG-051 管理后台角色资料页无上下文时空值崩溃白屏

| 项 | 内容 |
|---|---|
| 严重级别 | 一般（页面白屏，影响角色可维护性） |
| 影响范围 | 管理后台 `enterpriseInfo/basicInfo/index`（企业基本信息）、`associationInfo/basicInfo/index`（协会基本信息）；超管或其他无对应企业/协会上下文的账号直开 |
| 复现步骤 | 超管登录管理后台 → 直接访问 `#/enterpriseInfo/basicInfo/index` 或 `#/associationInfo/basicInfo/index` |
| 实际结果 | 页面空白；`enterpriseInfo` 抛 `TypeError: Cannot read properties of null (reading 'reviewList')`，`associationInfo` 抛 `Cannot read properties of null (reading 'reviewStatus')` |
| 期望结果 | 接口返回 `null` 时应展示空态或“暂无企业/协会信息”，不应整页白屏 |
| 根因 | `enterpriseInfo/basicInfo/index.vue` 第 160-163 行把接口结果直接赋给 `dataForm.value` 后取 `res.reviewList`；`associationInfo/basicInfo/index.vue` 同样直接取 `reviewStatus`；后端对无上下文账号返回 `null` 时未做兜底 |
| 用例处理 | `tests/web/test_web_admin_smoke.py::test_role_profile_pages_null_safe`（PERM-116）挂 `known_bug("BUG-051")`，断言两页无未捕获 JS 异常；修复后 XPASS 需摘标记。PERM-115 全菜单扫描仍排除这两页，避免同一问题重复报错 |
| 证据 | 2026-12-26 测试环境复现；PERM-116 单测 `1 xfailed`，两页均捕获到上述 JS 异常 |

---

## BUG-052 管理后台保存接口 5xx / 网络异常时无任何用户可见提示

| 项 | 内容 |
|---|---|
| 严重级别 | 严重（静默失败，用户无法判断是否保存成功，易重复提交） |
| 影响范围 | 管理后台全部写操作（统一走 `src/utils/request.ts` 的 axios 实例），如新闻资讯新增/编辑、配置类新增、供应发布等 |
| 复现步骤 | 平台/超管登录管理后台 → 新闻资讯 → 新增新闻填合法内容 → 保存请求返回 HTTP 500（或断网/超时） |
| 实际结果 | loading 关闭，页面无任何提示；弹窗保持打开，按钮恢复可点，用户不知道保存失败 |
| 期望结果 | 应提示“保存失败，请稍后重试”等可读错误，并保留已填内容 |
| 根因 | `request.ts` 响应拦截器只在业务码非 0 时 `ElMessage.error(res.msg)`；axios `error` 分支（HTTP 5xx、超时、断网）仅 `ElLoading.service(...).close()` 后 `Promise.reject(error)`，没有 `ElMessage.error`。业务调用方（如 `newsInformation/dialog/add-or-edit.vue` 的 `save()`）只有 `.then()` 没有 `.catch()` |
| 用例处理 | `tests/web/test_web_admin_forms.py::test_news_save_http_5xx_is_not_silent`（PERM-120）用 `page.route` 伪造 500，断言出现提示且不落库；当前挂 `known_bug("BUG-052")`。业务错误码路径由 PERM-119 正向覆盖（已有提示） |
| 证据 | 2026-12-26 测试环境，`--runxfail` 实跑失败点为 `assert 0 >= 1`（`.el-message` 计数 0），确认全程无 toast；库内无该标题记录 |

---

## BUG-053 管理后台请求进行中可重复提交，防重复提交逻辑失效

| 项 | 内容 |
|---|---|
| 严重级别 | 一般（会产生重复业务数据，取决于接口是否幂等） |
| 影响范围 | 管理后台所有可提交表单与操作按钮（统一 `request.ts` 防重 + `ElLoading` 遮罩） |
| 复现步骤 | 新闻资讯 → 新增新闻填合法内容 → 保存接口响应延迟 1.5s → 请求未返回时再次点击“确定” |
| 实际结果 | 第二次点击生效，浏览器先后发出 2 次相同 `POST /news`（仅 `t` 时间戳不同），即请求进行中可重复提交 |
| 期望结果 | 请求进行中应拦截二次提交：按钮置 loading/禁用，或全局遮罩真正挡住点击，只发 1 次请求 |
| 根因 | ① `request.ts` 第 76 行 `const interval = 0`，第 78 行判定 `requestObj.time - s_time < interval` 恒为 false，重复提交拦截是死代码；② `ElLoading.service({lock:true})` 遮罩 z-index 低于 `el-dialog`（2000+），弹窗内按钮仍可点，遮罩兜不住；③ 表单 `save()` 未给按钮加 loading/disabled |
| 用例处理 | `tests/web/test_web_admin_forms.py::test_news_save_blocks_duplicate_submit`（PERM-121）用 `page.route` 延迟 1.5s 返回，断言请求数应为 1；当前挂 `known_bug("BUG-053")`。用例内已断言遮罩确实出现，失败点只在请求数 |
| 证据 | 2026-12-26 测试环境实跑：`请求进行中仍发出 2 次提交`，两次 URL `.../api/news?t=1798291507121` 与 `?t=1798291509135`；遮罩可见且第二次点击未被拦截 |

---

## BUG-054 登录状态失效时保存仍提示「操作成功」并自动关闭表单

| 项 | 内容 |
|---|---|
| 严重级别 | 严重（误导性反馈：用户以为已保存，实际未写入，且表单被关闭、已填内容丢失） |
| 影响范围 | 管理后台全部经统一 axios 实例的写操作，业务码 400/401 的场景（token 过期、被其他会话顶掉） |
| 复现步骤 | 平台/超管登录管理后台 → 新闻资讯 → 新增新闻填合法内容 → 让保存请求返回 `{"code":401}` |
| 实际结果 | ① 弹出「您的登录状态已失效，请及时重新登录以继续操作」；② 同时出现「操作成功」提示（存活 500ms）；③ 提示关闭后表单弹窗自动关闭；④ 此时 `localStorage.maToken` 仍在，未点「重新登录」前不会清 token、不跳登录页 |
| 期望结果 | 登录失效只应提示重新登录：不出现任何成功提示，表单保持打开并保留已填内容，清 token 后回登录页 |
| 根因 | 现象稳定复现，机制待研发确认。已定位相关代码：`src/utils/request.ts` 第 122-124 行 `if (res.code === 400 \|\| res.code === 401) return handleAuthorized()`；`handleAuthorized`（同文件 135-150 行）用 `ElMessageBox.confirm(...).then(...)` 组织流程；`newsInformation/dialog/add-or-edit.vue` 的 `save()` 只有 `.then()` 且内部 `ElMessage.success({onClose: handleClose})`，异常态无 `.catch`、无失败分支 |
| 用例处理 | `tests/web/test_web_admin_forms.py::test_news_save_token_expired_flow`（PERM-122）用 `page.route` 伪造 `code:401`，断言「登录超时」文案正确、只发 1 次请求、无成功提示、表单不被自动关闭；当前挂 `known_bug("BUG-054")`。修复后 XPASS 需摘标记，并补跑机器上已登录态的清理 |
| 证据 | 2026-12-26 测试环境诊断输出：`box=True token=<仍在> dialog=False success=[]`（表单已被成功提示的 `onClose` 关闭），失败断言点 `登录失效却提示了保存成功: ['操作成功']` |

---

## 已修复（测试代码侧）

| 编号 | 说明 |
|---|---|
| FIX-002 | `pages/key_project_page.py` 中 `assert_filter_works` 被重复定义，后定义的弱断言（`count >= 0`）覆盖了强断言，导致筛选用例形同虚设 |
| FIX-003 | `BasePage.click_pagination_page()` 使用 `has-text()` 匹配页码，会误命中 `12` / `20` 等页码，改为精确文本匹配 |
| FIX-004 | `BasePage.get_pagination_pages()` 未过滤上一页/下一页按钮的空文本，导致页码列表混入空字符串 |
| FIX-005 | 供应大厅原筛选定位 `li[class*='mx-[12px]'] span` 命中的是首页分类入口（点击后跳转 `/supplyHall/search`），并非 in-place 筛选；改为搜索页"一级分类"行按钮（带 `aria-pressed`） |
| FIX-006 | `BasePage.get_active_filter_label()` 原按 class 少数派推断选中项，在 2 个筛选项时必然误判；改为按 `aria-pressed` → `.active-border` 可见 → 品牌蓝样式三级判定 |
| FIX-007 | `tests/base_page_test.py` 编辑时 `def` 行与 docstring 被合并到同一行，导致 `IndentationError` 使整个测试集无法收集 |
| FIX-008 | 配置项 `TEST_ENV` / `BROWSER_TYPE` / `RERUNS` / `PARALLEL_WORKERS` / `VIEWPORT_*` / `PLATFORM` / `DEVICE` 等定义后**完全未生效**：CLI 默认值写死并覆盖了配置，`env_urls` 映射是死代码。已改为「CLI 默认 None = 不覆盖」，并让 `BROWSER_TYPE` 真正选择浏览器内核、`RERUNS` 真正驱动重试 |
| FIX-009 | `.env.example` 的 `TEST_BASE_URL` 指向**生产**地址，照抄即打生产站点。已改回测试环境并改为可选覆盖项 |
| FIX-010 | `settings.base_url` 是可写字段且有非空默认值，导致 `--env staging/prod` 无法切换地址。已改为只读属性（由 `TEST_ENV` + `TEST_BASE_URL` 共同决定），并对非法环境名快速报错 |
| FIX-011 | `page` fixture 每个用例都先 `goto(base_url)` 加载首页，随后页面对象又 `open()` 一次，重复加载。全量耗时因此多出约 13 分钟。已去掉初始导航，改由 `BasePage.goto()` 等待网络空闲 |
| FIX-012 | `BasePage.assert_text_visible()` 直接 `locator.count()`，冷加载时接口数据尚未渲染，断言抢跑失败。已改为先 `wait_for(state="attached")` 再判断可见性 |
| FIX-013 | `BROWSER_SLOW_MO` 默认 500ms（每个动作额外延迟 0.5s），是全量耗时第二大来源。默认改为 0，本地可视化调试时再调高 |
| FIX-014 | 死配置项清理：删除 `api_url`（全项目未使用）、`EnvConfig`（`base_url` 的多余包装）、`SCREENSHOT_ON_PASS`（与 `--screenshot-all` 重复）、`ALLURE_RESULTS_DIR`（pytest-allure 不读该变量）、`SCREENSHOTS_DIR`（改为由 `REPORTS_DIR` 派生） |

---

## 复现脚本

本次采集使用的探针脚本位于仓库根目录的 `tmp_probe_*.py`（临时文件，收尾时已删除）。
如需重新采集，可参考 `docs/test_maintenance_guide.md` 中的"全站健康度巡检"章节自行编写。
