# 菜单 → 页面 → 接口映射（项目发布）

全量菜单 / 接口 / 权限审计结论见 `docs/menu_api_mapping_full.md`；本文只保留项目发布线的细节。

本文用于避免把“后端存在、但当前菜单不可达”的重复端点当成真实测试缺口。口径以当前前端源码和 `sys_menu` 为准，不靠接口名猜。

## 1. 项目发布菜单

`项目发布` 父菜单 ID `2329865884531040256`，当前有效子菜单只有：

| 菜单 | 菜单 ID | 前端组件 | 状态 |
|---|---|---|---|
| 项目信息发布 | `2329866130451472384` | `projectRelease/projectInformationRelease/index` | 有效，组件存在 |
| 重点项目 | `2329873653204131840` | `projectRelease/keyProjectManager/index` | `deleted=1`，组件不存在，遗留菜单 |

结论：当前后台的“重点项目”不是独立页面，而是“项目信息发布”列表里的“推荐 / 取消推荐”操作，落库字段 `project_info.top_status`。

## 2. 前端实际调用的接口

前端 API 模块：`zjw-manage-web/src/api/projectRelease/projectInformationRelease.ts`，基础路径 `/project`。

| 功能 | 方法 | 端点 | 权限标识 |
|---|---|---|---|
| 分页 | GET | `/project/page` | `projectRelease:projectInformationRelease:index:page` |
| 详情 | GET | `/project/{id}` | `...:index:info` |
| 新增 | POST | `/project` | `...:index:add` |
| 修改 | PUT | `/project/{id}` | `...:index:edit` |
| 删除 | DELETE | `/project/{ids}` | `...:index:del` |
| 审核 | POST | `/project/review` | `...:index:audit` |
| 下架 | PUT | `/project/take/{id}` | `...:index:takeDown` |
| 重新发布 | PUT | `/project/republish/{id}` | `...:index:takeUp` |
| 推荐 / 取消推荐 | POST | `/project/top/{id}/{oper}` | `...:index:top` |
| 分类根节点 | GET | `/project/category/root` | 项目发布页面字典 |
| 分类子树 | GET | `/project/category/sub-tree/{parentId}` | 项目发布页面字典 |

## 3. 企业类型到权限的链路

企业能否新增项目，不只看角色名，实际链路是：

```
enterprise_info.industry_id
  -> category.role_id（一级类型配置的角色编码）
  -> sys_user_role
  -> sys_role_menu
  -> sys_menu.authority
  -> 后端 @PreAuthorize
```

`category` 中 `type='project'` 的一级类型（建筑建造业 / 建筑服务业 / 建筑制造业 / 其它）`role_id` 都包含 `project`，所以行业类型正确时企业会拿到项目发布菜单权限。`EnterpriseRoleUpdateService` 在类型变更时会同步用户角色并刷新权限缓存。

已实测：

- 155 平台账号：`POST /project` 成功，直接落 `release/review_pass`。
- 企业 `17412340004`（行业 `300`）：`POST /project` 成功，落 `wait_audit/wait_review`。

## 4. 遗留端点

`/project/key/*` 共 8 个端点，是 `ProjectInfoController` 里与 `/project/*` 调用同一 service 的重复别名，权限为 `projectRelease:keyProjectManager:*`。当前前端没有 `keyProjectManager` 页面，菜单已 `deleted=1`，没有角色绑定，因此不计入“菜单可达”覆盖率。

清单见 `config/unreachable_endpoints.yaml`。

## 5. 覆盖率口径

- OpenAPI 全量：490 / 515 = **95.1%**
- 排除 8 个不可达重复别名：490 / 507 = **96.6%**

项目发布主链路 9 个端点全部已覆盖；“推荐/置顶”由 `tests/mixed/test_demand_project_state.py` 的 DPS-02 和 `test_project_top_permission_and_order` 覆盖。

## 6. 维护方式

1. 新增菜单必须能落到 `zjw-manage-web/src/views/<url>` 的组件。
2. 新增 API 必须能从前端 API 模块追到后端 `@RequestMapping` / `@PreAuthorize`。
3. 只有“菜单可达、接口真实被页面调用”的端点才计入有效覆盖；遗留/重复端点写入 `config/unreachable_endpoints.yaml` 并注明原因。
