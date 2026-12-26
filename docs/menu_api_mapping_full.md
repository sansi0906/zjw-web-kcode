# 全量菜单 / 接口 / 权限映射审计

本文回答“要不要再做一次全量映射”。结论：**要做，但不能只按接口名补，也不能把“权限缺口”当成“不可达”直接排除**。本轮已经用后端 113 个 Controller、515 个基线端点、`sys_menu` / `sys_role_menu` 做了一次全量权限映射，先把真实分类固化下来。

## 1. 口径

- 菜单层：`sys_menu.deleted=0` 的目录/菜单全部核对前端组件是否存在。
- 接口层：从后端 Controller 的 `@RequestMapping` / `@Get|Post|Put|Delete|PatchMapping` 提取路径，从 `@PreAuthorize` 提取权限标识；注释掉的 `@PreAuthorize` 不算。
- 权限层：`sys_menu.authority` 允许逗号分隔多个标识，按单个标识拆分；超管 `super_admin=1` 会拿全部菜单权限。
- 只有“权限标识不在任何有效菜单里”的端点，才是超管也进不去的真不可达；菜单存在但没绑角色的，属于“仅超管可达”，不能算不可达。

## 2. 全量结果

| 分类 | 数量 | 含义 |
|---|---:|---|
| 菜单权限可达 | 291 | 权限标识在有效菜单中，至少超管可达 |
| 公开接口 | 178 | 无 `@PreAuthorize`，匿名或登录即可 |
| 菜单存在但未绑角色 | 28 | 仅超管可达，普通业务角色 403 |
| 无有效菜单权限 | 14 | 超管也拿不到权限，真不可达或权限缺口 |
| 解析未命中 | 4 | `easyTrans` 2 个、`gw/ai-tool` 2 个，需单独确认 |

合计 515，与 OpenAPI 基线一致。

## 3. 无有效菜单权限的 14 个端点

### 3.1 遗留重复别名（8 个，确认排除）

`/project/key/*`，与 `/project/*` 调用同一 service，前端无页面、菜单已 `deleted=1`。已写入 `config/unreachable_endpoints.yaml`。

### 3.2 权限缺口（6 个，不能当遗留排除）

| 端点 | 权限标识 | 现状 |
|---|---|---|
| `GET /sys/post/page` | `sys:post:page` | `sys_menu` 无该权限，超管也 403 |
| `GET /sys/post/{id}` | `sys:post:info` | 同上 |
| `POST /sys/post` | `sys:post:save` | 同上 |
| `PUT /sys/post/{id}` | `sys:post:update` | 同上 |
| `DELETE /sys/post/{id}` | `sys:post:delete` | 同上 |
| `GET /trade-lead/{id}` | `operationService:tradeLeadManagement:index:info` | 菜单只有 `:page`，列表能进、详情 403 |

这两组不是“接口不存在”，而是**功能可达性缺口**：

- 岗位管理整块没有菜单/权限，前后端都有代码，但任何角色都进不去。
- 交易线索有列表菜单，没有详情按钮权限，点详情会 403。

### 3.3 运行时权限不一致（BUG-049）

| 端点 | 菜单/角色绑定 | 现状 |
|---|---|---|
| `PUT /demand-release/republish/{id}` | 平台角色 `platform` 已绑定 `requirementRelease:requirementReleaseList:index:takeUp`；平台菜单也显示“上架” | 平台账号调用返回 403“没有权限, 禁止访问”；同一账号下架 `takeDown` 正常；超管调用可成功 |

这不是“菜单没绑角色”，也不是服务层状态机问题：平台角色（role_id `2328507242854621184`）对“需求上架”菜单（menu_id `2329854215373332480`，authority `requirementRelease:requirementReleaseList:index:takeUp`）的 `sys_role_menu.deleted` 为 `1`，授权数据被逻辑删除，但平台后台菜单仍显示“上架”。同一角色对供应/设备/材料的 takeUp 均存在 `deleted=0` 的有效绑定，所以只有需求重发 403；超管走 `super_admin` 兜底，不受影响。修复应在授权数据侧把该行恢复为 `deleted=0`，不需要改接口鉴权代码。

已固化为回归：

- `tests/api/test_project_demand_lifecycle.py::test_demand_republish_platform_permission`（API-205，BUG-049，xfail）
- 主链路 `test_demand_publish_lifecycle`（API-204）暂时用超管验证重发后的状态机，不把缺陷混进主链路。

已固化为回归：

- `tests/api/test_permission_gap_scan.py::test_sys_post_read_expected_available`（API-193，BUG-048）
- `tests/api/test_permission_gap_scan.py::test_sys_post_write_denied_for_super_admin`（API-194）
- `tests/api/test_permission_gap_scan.py::test_area_province_city_cache_name_bug`（API-196，BUG-047）
- 交易线索详情沿用 `tests/mixed/test_config_content_core_endpoints.py::test_trade_lead_page_and_detail`（BUG-016）

`province-city` 的 400 不是参数问题：缓存名 `province_city_10m_30m_1024` 含下划线，`RedissonSpringExtCacheManager` 按 `_` 拆分后把 `city` 当成 TTL，`DurationStyle.detectAndParse("city")` 固定抛错。该接口当前前端未引用，但属于真实接口缺陷。

建议登记为缺陷或权限配置缺口，不要从覆盖率分母里删掉；否则会把“功能不可用”包装成“覆盖率提升”。

## 4. 菜单存在但未绑角色的 28 个端点

集中在：

- `/monitor/cache/*`、`/monitor/server/*`、`/monitor/user/*`
- `/sys/log/login|operate|exception|sql/*`
- `/message/sms/*`

这些菜单在 `sys_menu` 中存在，但 `sys_role_menu` 没有角色绑定，结果是：

- 超管可以访问；
- 平台运营、协会、企业等普通角色全部 403。

如果这些页面本来就只给超管用，这是预期；如果要给运营用，就是漏绑角色。日常回归可以继续用超管覆盖，但不能算“普通角色可达”。

## 5. 解析未命中的 4 个端点

| 端点 | 判断 |
|---|---|
| `GET /easyTrans/proxy/{x}/findById/{x}` | 内部数据透传，非页面入口 |
| `POST /easyTrans/proxy/{x}/findByIds` | 同上 |
| `GET /gw/ai-tool/list` | 公开 AI 工具列表，需确认是否仍被前端调用 |
| `GET /gw/ai-tool/category-counts` | 公开 AI 工具分类计数，需确认是否仍被前端调用 |

这 4 个不影响当前分母，后续单独确认，不和项目发布线混在一起。

## 6. 覆盖率怎么算

当前口径 `515 - 8 = 507`，覆盖 `490`，有效覆盖 **96.6%**，仍然成立。

不建议现在把 `sys/post`、`trade-lead`、`monitor/sms/log` 从分母删除：

- `sys/post`、`trade-lead` 是权限缺口，删掉会掩盖缺陷；
- `monitor/sms/log` 是仅超管可达，不是不可达；
- 真正该排除的仍然只有 8 个 `/project/key/*` 遗留别名。

如果后续产品确认 `sys/post` 整块下线、`trade-lead` 详情不做，再把它们写入 `config/unreachable_endpoints.yaml`，并同步调整分子分母；在确认之前保持现状。

### 6.1 有效未命中的 17 个端点

| 分组 | 端点 | 处置 |
|---|---|---|
| 缓存 DELETE（3） | `/monitor/cache/delCacheAll`、`delCacheKey/{x}`、`delCacheKeys/{x}` | 按用户约束不测，避免清空共享缓存；只保留只读验证 |
| OCR（1） | `POST /ocr/lic` | 按用户约束不碰 OCR |
| 敏感词（6） | `/sys/sensitive` 的 GET/POST/PUT/DELETE、`PUT .../enable/{x}`、`POST .../import` | 全接口实测 `HTTP 200 + code=500101`，BUG-039 阻塞；已有 `known_bug("BUG-039")` 断言“正确行为可用”，修复前不能做正常写生命周期 |
| 在线用户（1） | `DELETE /monitor/user/{x}` | 强制踢出，会删 Redis token 与 `sys_user_token`；可选方案是用临时协会账号登录后踢临时 token，属于安全但未纳入本轮的写链路 |
| 根路径（1） | `GET /` | 服务入口，不是业务接口 |
| 内部透传（3） | `GET /easyTrans/proxy/{x}/findById/{x}`、`POST .../find-by-field`、`POST .../findByIds` | 内部数据透传，非页面入口 |
| 外部/公开（2） | `GET /gw/sms/code/{x}/{x}`、`POST /gw/weixin/pub/signature/get` | 短信/微信签名，前端另有入口，未确认可安全消耗 |

新增的新闻链路（`POST /news`、`PUT /news/{id}`、`PUT /news/top|enable/{id}/{oper}`、`DELETE /news/{id}`）在静态基线上原本已被识别，因此不改变 490/507 的计数；本轮补的是“后台表单 → 请求体 → 数据库 → 官网详情 → 二次编辑”的语义与真实消费，而不是刷端点数量。

## 7. 下一步

1. `sys/post` 5 个端点和 `trade-lead` 详情已补最小复现：岗位管理 403（BUG-048）、列表进详情 403（BUG-016）；分别见 API-193/194 和 BUG-016。
2. 跟产品确认 `monitor/sms/log` 是否只给超管；如果要给运营，补角色绑定后再补普通角色用例。
3. 确认 `gw/ai-tool` 两个公开接口是否仍在使用；不用则登记遗留。
4. 缓存只读已验证 `info`、按 token 前缀查 Key、按 token Key 读值；3 个 DELETE 按风险不测，`getCacheKeys` 全库扫描主动跳过。
5. 全量菜单页面组件已核对存在；后续新增菜单继续按“菜单→组件→API 模块→后端权限”四段校验，不再按接口名猜。
6. `demand-release/republish` 的平台角色 403 已按 BUG-049 定位到 `sys_role_menu.deleted=1`；恢复该授权行后 API-205 会从 xfail 转为 XPASS，届时摘掉 `known_bug` 标记即可。
7. 管理后台 UI 已补 4 个角色 × 核心菜单冒烟（PERM-101~104），并新增 PERM-115 按 `sys_menu` 全量扫描 59 个页面菜单路由（排除超管无上下文的 2 个角色资料页），检查路由生效、非白屏、无未捕获 JS 异常、无 `/api/` 5xx；另用 PERM-116 单独验证这 2 个角色资料页在无上下文时不得崩溃白屏，`reviewList`/`reviewStatus` 空值问题登记为 BUG-051；同时扩展到项目/需求/企业/供应写链路与新闻资讯（PERM-105~114）；后续新增页面按同一模式追加路由和四层断言。
8. 新闻资讯写生命周期已由 API-216 固化：新增、修改、置顶/取消、禁用/启用、删除，并用公开列表验证启停消费。后台 UI 侧由 PERM-117 覆盖列表“启用/置顶”开关 → `PUT /news/enable|top` → `news_info` → 公开列表，PERM-118 覆盖必填项缺失不提交、标题 50 字与简介 150 字上限截断。接口边界由 API-217 固化：缺标题/简介超 200 字不落库，不存在主键修改/删除、非法启用操作、重复启用/取消置顶均返回业务错误。
