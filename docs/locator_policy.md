# 元素定位规范（减少改版误伤）

## 为什么要统一
现有用例里混杂了「文案 + 宽度阈值 + 类名」定位（例如『宽度 > 200 且文案是"行业动态"的 div』）。
这类定位在改版时最容易被误伤：改文案、调字号、换布局都会让用例失败，但页面功能其实没坏。
目标是把「定位」和「断言」拆开：定位尽量稳，断言只关注业务事实。

## 定位优先级（从高到低）
1. **`data-testid`**：首选，前端加属性零成本、改名不影响业务。
   `page.get_by_test_id("floor-nav")`
2. **语义定位**：`get_by_role("button", name="智能建造")`、`get_by_label`、`get_by_placeholder`。
   适合按钮、输入框、tab。
3. **稳定业务属性**：`nav.floor-nav`、`.home-rail`、`.n-pagination-item` 这类结构性类名。
   改版时一般保留，但需要在改版清单里确认。
4. **文案精确匹配**：`:text-is("产业政策")`，仅用于「文案本身就是需求」的场景（导航、tab 名称）。
5. **尺寸/位置特征**：只允许出现在「布局类用例」的断言里，不允许出现在定位里。

## 后端/前端协作建议
- 给以下元素补 `data-testid`：楼层导航、TOP、五个楼层 section、tab 组、列表容器、空态容器、分页器。
  命名用 `模块-用途`，如 `floor-nav`、`tab-policy`、`list-news`、`empty-state`。
- 前端改版时在 MR 描述里列出「被移除/重命名的类名」，测试据此评估用例影响面。

## 工具支持
`support/ui.py`：

```python
from support.ui import by_testid, first_visible

by_testid(page, "floor-nav")            # 有 testid 用 testid，没有则回退 CSS
first_visible(page, ".n-card")          # 过滤 0 宽隐藏副本（H5 双份 DOM 必用）
```

`by_testid(page, tid, fallback="...")` 会先尝试 `[data-testid=...]`，不存在时用 fallback，
这样前端补属性前后用例都能跑，可以渐进迁移，不必一次性改造。

## 迁移节奏
1. 新写用例一律走 `by_testid` / 语义定位；
2. 改版触达的旧用例顺手迁移；
3. 不为了迁移而迁移——功能稳定的用例保持现状，优先保证回归可信度。
