# -*- coding: utf-8 -*-
"""供应大厅（PC）组件层：只读事实，不做断言。

三个页面对象对应三条链路：
    SupplyLanding   落地页 /supplyHall   （5 个分区 + 统计 + 首屏搜索）
    SupplyList      列表页 /supplyHall/search  （筛选 / 品牌 / 分页 / 空态）
    SupplyDetail    详情页 /buildEquipmentWoker/detail/<双次 URL 编码的 {type,id}>

为什么单独抽一层：这 7 个板块都是「列表 + 筛选 + 分页 + 详情」，把读结构的能力
沉在这里，后面铺产业政策/价格信息时只换 selctor 常量，用例层写法完全不动。

实测要点（2026-12-07）：
- 落地页 5 个分区是 section:has(article)，标题 h2 + 描述 + 查看全部 + 2 个子类；
- 「查看全部」是**同页跳转**，不是 window.open（和首页楼层不同，别照抄）；
- 商品卡在 PC 是 <article>，innerText 依次是 标题 / 标签 / 地区 / 价格；
- 详情页是**新标签页**，URL 里是 URL 编码两次的 {"type":"building_materials","id":"..."}；
- 列表页每页 30 条，分页用 naive-ui：.n-pagination-item--active / --disabled。
"""
from __future__ import annotations

import time
from urllib.parse import unquote, urlparse, parse_qs

from playwright.sync_api import Locator, Page

from pages.base import BasePage
from support import registry
from support.ui import click_until_url, settle

SITE = "supply_hall_web"


def decode_payload(url: str) -> dict:
    """详情页 URL 里的 {type,id} 被编码了两次，解到能 json 解析为止"""
    import json

    raw = url.split("/detail/")[-1].split("?")[0]
    for _ in range(3):
        if "%" not in raw:
            break
        raw = unquote(raw)
    try:
        return json.loads(raw)
    except Exception:
        return {}


class SupplyBase(BasePage):
    def __init__(self, page: Page, site: str = SITE) -> None:
        super().__init__(page, registry.site(site), site)

    # ---------- 通用 ----------

    def url(self) -> str:
        return self.page.url

    def query(self) -> dict:
        return {k: v[0] for k, v in parse_qs(urlparse(self.page.url).query).items()}

    def text(self) -> str:
        return self.page.locator("body").inner_text()

    def first_visible(self, locator):
        """H5/PC 都有重复 DOM（H5 同一区块渲染两份），统一取第一个可见节点"""
        for i in range(locator.count()):
            item = locator.nth(i)
            if item.is_visible():
                return item
        return locator.first

    def _wait_url_change(self, before: str, timeout: int = 6000) -> str:
        """点击筛选/分页后等 URL 真正改写；用 wait_for_timeout 驱动事件循环。"""
        deadline = time.monotonic() + timeout / 1000
        while time.monotonic() < deadline:
            if self.page.url != before:
                return self.page.url
            settle(self.page)
        return self.page.url

    def _wait_query(self, key: str, value: str | None = None, timeout: int = 6000) -> str:
        """等 URL 查询串出现指定参数（可限定值），避免拿到 SPA 分次改写中的半成品地址。"""
        deadline = time.monotonic() + timeout / 1000
        while time.monotonic() < deadline:
            got = {k: v[0] for k, v in parse_qs(urlparse(self.page.url).query).items()}
            if key in got and (value is None or got[key] == value):
                return self.page.url
            settle(self.page)
        return self.page.url

    def _wait_query_absent(self, keys: list[str], timeout: int = 6000) -> str:
        deadline = time.monotonic() + timeout / 1000
        while time.monotonic() < deadline:
            got = {k: v[0] for k, v in parse_qs(urlparse(self.page.url).query).items()}
            if all(k not in got for k in keys):
                return self.page.url
            settle(self.page)
        return self.page.url

    def _wait_query_change(self, key: str, before: str | None, timeout: int = 6000) -> str:
        deadline = time.monotonic() + timeout / 1000
        while time.monotonic() < deadline:
            got = {k: v[0] for k, v in parse_qs(urlparse(self.page.url).query).items()}
            if key in got and (not before or got[key] != before):
                return self.page.url
            settle(self.page)
        return self.page.url

    def _settle_list(self) -> None:
        """URL/筛选态到位后给列表回填留一个短窗口，再做布局稳定判定。"""
        settle(self.page)
        settle(self.page, timeout=2000)

    def _wait_titles_change(self, before: list[str], timeout: int = 8000) -> None:
        get_titles = getattr(self, "titles", None)
        if get_titles is None:
            return
        deadline = time.monotonic() + timeout / 1000
        while time.monotonic() < deadline:
            cur = get_titles()
            if cur and cur != before:
                return
            settle(self.page)


class SupplyLanding(SupplyBase):
    """落地页：统计条 / 5 个分区 / 搜索 / 查看全部"""

    def ready(self) -> "SupplyLanding":
        self.page.wait_for_selector("article", timeout=25000)
        # 等 5 个分区都挂上后再做布局稳定判定，替代固定 800ms。
        try:
            self.page.wait_for_function(
                """(n) => [...document.querySelectorAll('section')]
                   .filter(s => s.querySelector('article') && s.getBoundingClientRect().width > 2).length >= n""",
                arg=len(self.cfg.get("sections", [])),
                timeout=10000,
            )
        except Exception:
            pass
        settle(self.page, timeout=2000)
        return self

    # ---------- 首屏 ----------

    def nav_texts(self) -> list[str]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('header a, nav a')]
                 .map(a => (a.innerText || '').trim()).filter(Boolean)"""
        )

    def stats(self) -> list[dict]:
        """4 项指标：数值 + 文案（500+ 商品种类 / 10万+ 在售商品 …）"""
        return self.page.evaluate(
            """() => {
              const out = [];
              const nodes = [...document.querySelectorAll('section *')].filter(e => e.children.length === 0);
              for (const e of nodes) {
                const t = (e.innerText || '').trim();
                if (/^(\\d+\\+|\\d+万\\+|\\d+分钟)$/.test(t)) {
                  let p = e.parentElement, label = '';
                  for (let i = 0; i < 3 && p; i++, p = p.parentElement) {
                    const sib = [...(p.children || [])].map(x => (x.innerText || '').trim())
                      .filter(x => x && !/^(\\d+\\+|\\d+万\\+|\\d+分钟)$/.test(x));
                    if (sib.length) { label = sib[0]; break; }
                  }
                  out.push({value: t, label});
                }
              }
              const seen = new Set();
              return out.filter(o => !seen.has(o.value + o.label) && seen.add(o.value + o.label));
            }"""
        )

    def search_input(self):
        return self.first_visible(self.page.locator("input[placeholder*='搜索']"))

    def search(self, keyword: str) -> None:
        """输入关键词并点「搜索」，等结果页加载"""
        self.search_input().fill(keyword)
        click_until_url(
            self.page,
            self.first_visible(self.page.get_by_text("搜索", exact=True)),
            "/supplyHall/search",
            timeout=8000,
            desc="供应大厅搜索未跳转",
        )
        self._wait_query("keyword", keyword)
        for key in self.cfg.get("search", {}).get("result_params", []):
            self._wait_query(key)
        self._settle_list()

    def submit_empty_search(self) -> str:
        """空输入直接提交，返回跳转后的 URL（不跳则返回原 URL）"""
        before = self.page.url
        self.first_visible(self.page.get_by_text("搜索", exact=True)).click()
        settle(self.page, timeout=2000)
        return self.page.url if self.page.url != before else before

    # ---------- 5 个分区 ----------

    def sections(self) -> list[dict]:
        """每个分区：标题 / 描述 / 子类（标题+描述）/ 商品卡"""
        return self.page.evaluate(
            """(cfg) => {
              const vis = e => {const r = e.getBoundingClientRect();
                                return r.width > 2 && r.height > 2;};
              const lines = s => (s.innerText || '').split('\\n').map(x => x.trim()).filter(Boolean);
              const secs = [...document.querySelectorAll('section')].filter(s => s.querySelector('article') && vis(s));
              return secs.map(s => {
                const L = lines(s);
                const title = L[0] || '';
                const desc = L[1] || '';
                const subs = (cfg.subs || []).map(sub => {
                  const i = L.findIndex(x => x === sub.title);
                  return {title: sub.title, desc: i >= 0 ? (L[i + 1] || '') : ''};
                });
                const cards = [...s.querySelectorAll('article')].filter(vis).map(a => {
                  const al = lines(a);
                  const isPrice = x => /元\\s*\\//.test(x) || /^(?:¥\\s*)?(?:面议|电联|详情电话咨询)$/.test(x.trim());
                  const price = al.find(isPrice) || '';
                  const region = al.find(x => /省|市|区|县/.test(x) && !isPrice(x)) || '';
                  const badges = al.filter(x => x !== al[0] && x !== price && x !== region);
                  return {title: al[0] || '', price, region, badges,
                          has_img: !!a.querySelector('img')};
                });
                return {title, desc, subs, cards};
              });
            }""",
            self.cfg["sections"],
        )

    def view_all_buttons(self) -> Locator:
        return self.page.get_by_text("查看全部", exact=True)

    def view_all_count(self) -> int:
        return self.view_all_buttons().count()

    def click_view_all(self, index: int = 0) -> str:
        """点第 index 个「查看全部」——同页跳转到列表页"""
        target = self.cfg["sections"][index]["view_all"]
        click_until_url(
            self.page,
            self.view_all_buttons().nth(index),
            "/supplyHall/search",
            timeout=8000,
            desc="「查看全部」未跳转列表页",
        )
        self._wait_query("productType", target.get("productType"))
        for key in target.get("params", []):
            self._wait_query(key)
        settle(self.page, timeout=2000)
        return self.page.url

    def cards(self) -> list[dict]:
        """落地页全部商品卡（跨分区）"""
        return self.page.evaluate(
            """() => {
              const vis = e => {const r = e.getBoundingClientRect(); return r.width > 2 && r.height > 2;};
              return [...document.querySelectorAll('article')].filter(vis).map(a => {
                const al = (a.innerText || '').split('\\n').map(x => x.trim()).filter(Boolean);
                const isPrice = x => /元\\s*\\//.test(x) || /^(?:¥\\s*)?(?:面议|电联|详情电话咨询)$/.test(x.trim());
                const price = al.find(isPrice) || '';
                const region = al.find(x => /省|市|区|县/.test(x) && !isPrice(x)) || '';
                return {title: al[0] || '', price, region,
                        badges: al.filter(x => x !== al[0] && x !== price && x !== region),
                        has_img: !!a.querySelector('img')};
              });
            }"""
        )

    def open_product(self, index: int = 0) -> Page:
        """点第 index 张商品卡，返回新标签页（详情）"""
        ctx = self.page.context
        card = self.first_visible(self.page.locator("article"))
        if index:
            card = self.page.locator("article").nth(index)
        card.scroll_into_view_if_needed()
        with ctx.expect_page(timeout=8000) as info:
            card.click()
        detail = info.value
        detail.wait_for_load_state("domcontentloaded", timeout=15000)
        try:
            detail.wait_for_function(
                "() => /产品编号/.test(document.body.innerText || '')", timeout=10000
            )
        except Exception:
            pass
        settle(detail, timeout=2000)
        return detail

    def hover_first_card(self) -> dict:
        """悬停首张商品卡：返回指针形态与悬停前后几何（判布局抖动）"""
        card = self.first_visible(self.page.locator("article"))
        card.scroll_into_view_if_needed()
        before = card.bounding_box()
        card.hover()
        settle(self.page)
        after = card.bounding_box()
        cursor = card.evaluate("el => getComputedStyle(el).cursor")
        return {"cursor": cursor, "before": before, "after": after}

    def lazy_load(self) -> None:
        """逐张把商品卡滚进视口，触发队列懒加载并等图片开始下载。

        2026-12-28 前端上线图片懒加载（`components/AppImage.vue` + `utils/imageQueue.ts`）：
        卡片图 `queued` 且初始 `src` 为空，靠 IntersectionObserver 进视口后才排队取图。
        因此**跳跃式** `scrollTo(height * ratio)` 会让中间卡片永不进入视口、一直无 src，
        后续「图片是否加载完成」的断言会误判成破图。必须逐卡滚入视口。
        """
        cards = self.page.locator("article")
        count = cards.count()
        for i in range(count):
            cards.nth(i).scroll_into_view_if_needed(timeout=8000)
            self.page.wait_for_timeout(80)
        settle(self.page)

    def boxes_of_cards(self) -> list[dict]:        return self.page.evaluate(
            """() => {const vis=e=>{const r=e.getBoundingClientRect();return r.width>2&&r.height>2;};
              return [...document.querySelectorAll('article')].filter(vis).map(a=>{
                const r = a.getBoundingClientRect();
                return {x: Math.round(r.x), y: Math.round(r.y),
                        width: Math.round(r.width), height: Math.round(r.height)};});}"""
        )

    def scroll_width(self) -> dict:
        return self.page.evaluate(
            """() => ({sw: document.documentElement.scrollWidth,
                      cw: document.documentElement.clientWidth})"""
        )


class SupplyList(SupplyBase):
    """列表页：产品类型 / 租售状态 / 一级二级分类 / 品牌 / 清空 / 分页 / 空态"""

    def ready(self) -> "SupplyList":
        self.page.wait_for_selector("section[aria-label='筛选条件']", timeout=25000)
        # 列表接口回填：有商品卡 / 分页 / 空态任一出现即算就绪。
        try:
            self.page.wait_for_function(
                """() => document.querySelector('.n-pagination-item')
                    || [...document.querySelectorAll('article')].some(a => a.getBoundingClientRect().height > 2)
                    || /暂无|没有找到|无数据/.test(document.body.innerText || '')""",
                timeout=15000,
            )
        except Exception:
            pass
        settle(self.page, timeout=2000)
        return self

    # ---------- 面包屑 ----------

    def crumb(self) -> list[str]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('.n-breadcrumb-item__link, .n-breadcrumb-item')]
                 .map(e => (e.innerText || '').trim()).filter(Boolean)"""
        )

    # ---------- 枚举与激活态 ----------

    def _tabs(self, section: str) -> list[dict]:
        return self.page.evaluate(
            """(label) => {
              const s = [...document.querySelectorAll("section[aria-label='" + label + "']")][0];
              if (!s) return [];
              return [...s.querySelectorAll('button')].map(b => ({
                text: (b.innerText || '').trim(),
                pressed: b.getAttribute('aria-pressed')}));
            }""",
            section,
        )

    def product_types(self) -> list[dict]:
        return self._tabs("产品类型与租售状态")[:3]

    def rental_status(self) -> list[dict]:
        return self._tabs("产品类型与租售状态")[3:5]

    def click_tab(self, text: str) -> str:
        btn = self.first_visible(
            self.page.locator("section[aria-label='产品类型与租售状态'] button").filter(has_text=text)
        )
        rental = next(
            (x for x in self.cfg["list"]["rental_status"] if x["text"] == text), None
        )
        product = next(
            (x for x in self.cfg["list"]["product_types"] if x["text"] == text), None
        )
        key = "rentalStatus" if rental else "productType"
        value = (rental or product or {}).get("param")
        before = self.page.url
        btn.click()
        if value:
            self._wait_query(key, value)
        else:
            self._wait_url_change(before)
        self._settle_list()
        return self.page.url

    def _filter_row(self, label: str) -> list[str]:
        """筛选条件里的某一行（一级分类/二级分类/品牌）按钮文案"""
        return self.page.evaluate(
            """(label) => {
              const s = [...document.querySelectorAll("section[aria-label='筛选条件']")][0];
              if (!s) return [];
              const row = [...s.querySelectorAll('div')].find(d =>
                  (d.innerText || '').trim().startsWith(label) &&
                  [...d.querySelectorAll('button')].length > 0 &&
                  (d.children.length > 0));
              if (!row) return [];
              return [...row.querySelectorAll('button')].map(b => (b.innerText || '').trim()).filter(Boolean);
            }""",
            label,
        )

    def cat1_options(self) -> list[str]:
        return self._filter_row("一级分类")

    def cat2_options(self) -> list[str]:
        return self._filter_row("二级分类")

    def click_filter(self, label: str, text: str) -> str:
        """点某一筛选行里的指定选项"""
        row = self.first_visible(
            self.page.locator("section[aria-label='筛选条件'] button").filter(has_text=text)
        )
        key = "category1Id" if "一级" in label else "category2Id"
        before = self.query().get(key)
        before_titles = self.titles()
        row.click()
        self._wait_query_change(key, before)
        if "一级" in label:
            self._wait_titles_change(before_titles)
        self._settle_list()
        return self.page.url

    def active_filters(self) -> list[str]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll("section[aria-label='筛选条件'] button")]
                 .filter(b => b.getAttribute('aria-pressed') === 'true')
                 .map(b => (b.innerText || '').trim())"""
        )

    def expand_filters(self) -> list[str]:
        """展开更多筛选信息，返回展开后的品牌选项"""
        if self.page.get_by_text(self.cfg["list"]["expand_text"], exact=True).count():
            self.first_visible(self.page.get_by_text(self.cfg["list"]["expand_text"], exact=True)).click()
            try:
                self.page.wait_for_function(
                    """() => {const s=[...document.querySelectorAll("section[aria-label='筛选条件']")][0];
                       return !!s && (s.innerText || '').includes('品牌');}""",
                    timeout=6000,
                )
            except Exception:
                pass
            settle(self.page, timeout=2000)
        return self._filter_row("品牌")

    def collapse_filters(self) -> str:
        btn = self.first_visible(self.page.get_by_text(self.cfg["list"]["collapse_text"], exact=True))
        btn.click()
        try:
            self.page.wait_for_function(
                """() => {const s=[...document.querySelectorAll("section[aria-label='筛选条件']")][0];
                   return !!s && !(s.innerText || '').includes('品牌');}""",
                timeout=6000,
            )
        except Exception:
            pass
        settle(self.page, timeout=2000)
        return self.page.evaluate(
            """() => {const s=[...document.querySelectorAll("section[aria-label='筛选条件']")][0];
               return s ? (s.innerText || '').includes('品牌') : false;}"""
        )

    def brands_expanded(self) -> list[str]:
        return self._filter_row("品牌")

    def click_brand(self, text: str) -> str:
        btn = self.first_visible(
            self.page.locator("section[aria-label='筛选条件'] button").filter(has_text=text)
        )
        btn.click()
        self._wait_query("brandId")
        self._settle_list()
        return self.page.url

    def clear_all(self) -> str:
        self.first_visible(self.page.get_by_text(self.cfg["list"]["clear_all_text"], exact=True)).click()
        self._wait_query_absent(["category1Id", "category2Id", "brandId"])
        self._settle_list()
        return self.page.url

    # ---------- 商品列表 ----------

    def items(self) -> list[dict]:
        return self.page.evaluate(
            """() => {const vis=e=>{const r=e.getBoundingClientRect();return r.width>2&&r.height>2;};
              return [...document.querySelectorAll('article')].filter(vis).map(a=>{
                const al=(a.innerText||'').split('\\n').map(x=>x.trim()).filter(Boolean);
                const isPrice = x => /元\\s*\\//.test(x) || /^(?:¥\\s*)?(?:面议|电联|详情电话咨询)$/.test(x.trim());
                const price=al.find(isPrice)||'';
                const region=al.find(x=>/省|市|区|县/.test(x)&&!isPrice(x))||'';
                return {title: al[0]||'', price, region,
                        badges: al.filter(x=>x!==al[0]&&x!==price&&x!==region),
                        has_img: !!a.querySelector('img')};
              });}"""
        )

    def titles(self) -> list[str]:
        return [i["title"] for i in self.items()]

    def count(self) -> int:
        return len(self.items())

    # ---------- 分页 ----------

    def pager(self) -> dict:
        return self.page.evaluate(
            """() => {
              const items = [...document.querySelectorAll('.n-pagination-item')];
              const nums = items.filter(e => /^\\d+$/.test((e.innerText || '').trim()));
              const active = items.find(e => (e.className || '').includes('--active'));
              const buttons = items.filter(e => (e.className || '').includes('--button'));
              const disabled = items.filter(e => (e.className || '').includes('--disabled'));
              return {pages: nums.map(e => e.innerText.trim()),
                      active: active ? active.innerText.trim() : '',
                      prev_disabled: buttons.length ? (buttons[0].className || '').includes('--disabled') : null,
                      next_disabled: buttons.length > 1
                          ? (buttons[buttons.length - 1].className || '').includes('--disabled') : null,
                      disabled_count: disabled.length};
            }"""
        )

    def goto_page(self, n: int) -> str:
        """点页码 n（naive-ui 分页项是 div，文案就是页码）"""
        items = self.page.locator(".n-pagination-item")
        for i in range(items.count()):
            item = items.nth(i)
            if item.inner_text().strip() != str(n):
                continue
            if not item.is_visible():
                continue
            before = self.query().get("page")
            before_titles = self.titles()
            item.click()
            self._wait_query_change("page", before)
            self._wait_titles_change(before_titles, timeout=12000)
            self._settle_list()
            return self.page.url
        raise AssertionError(f"分页控件里找不到可点击的页码 {n}")

    def click_next(self) -> str:
        btns = self.page.locator(".n-pagination-item--button")
        before = self.query().get("page")
        before_titles = self.titles()
        self.first_visible(btns.nth(1 if btns.count() > 1 else 0)).click()
        self._wait_query_change("page", before)
        self._wait_titles_change(before_titles, timeout=12000)
        self._settle_list()
        return self.page.url

    def empty(self) -> bool:
        return self.page.evaluate(
            """(kw) => (document.body.innerText || '').includes(kw)""",
            self.cfg["list"]["empty_text"],
        )

    def scroll_width(self) -> dict:
        return self.page.evaluate(
            """() => ({sw: document.documentElement.scrollWidth,
                      cw: document.documentElement.clientWidth})"""
        )


class SupplyDetail(SupplyBase):
    """详情页：面包屑 / 标题 / 价格 / 7 个字段 / 动作 / 店内推荐"""

    def ready(self) -> "SupplyDetail":
        # 详情字段是异步接口渲染：等「产品编号」进入正文再断言，
        # 否则并行时会读到字段尚未渲染的页面（SUP-W-026 曾偶发 None）。
        try:
            self.page.wait_for_function(
                "() => /产品编号/.test(document.body.innerText || '')", timeout=25000
            )
        except Exception:
            pass
        settle(self.page, timeout=2000)
        return self

    def crumb(self) -> list[str]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('.n-breadcrumb-item__link, .n-breadcrumb-item')]
                 .map(e => (e.innerText || '').trim()).filter(Boolean)"""
        )

    def title(self) -> str:
        return self.page.evaluate(
            """() => {const t=(document.body.innerText||'').split('\\n').map(s=>s.trim()).filter(Boolean);
                for (const k of ['产品编号','产品品牌']) {
                  const i = t.indexOf(k);
                  if (i > 0) return t[i - 2] || t[i - 1] || '';
                }
                return '';}"""
        )

    def price(self) -> str:
        return self.page.evaluate(
            """() => {const t=(document.body.innerText||'');
                const m=t.match(/\\d[\\d,]*(?:\\.\\d+)?\\s*元\\s*\\/\\s*[^\\s\\n]+|(?:¥\\s*)?(?:面议|电联|详情电话咨询)/);
                return m ? m[0] : '';}"""
        )

    def fields(self) -> dict:
        """{字段名: 值}；空值返回 ''（用来识别占位缺失）"""
        return self.page.evaluate(
            """(keys) => {
              const t = (document.body.innerText || '').split('\\n').map(s => s.trim()).filter(Boolean);
              const out = {};
              for (const k of keys) {
                const i = t.indexOf(k);
                if (i < 0) { out[k] = null; continue; }
                const nxt = t[i + 1] || '';
                out[k] = keys.includes(nxt) ? '' : nxt;
              }
              return out;
            }""",
            self.cfg["detail"]["fields"],
        )

    def payload(self) -> dict:
        return decode_payload(self.page.url)

    def has_block(self, name: str) -> bool:
        return name in self.text()

    def recommend_titles(self) -> list[str]:
        return self.page.evaluate(
            """() => {const t=(document.body.innerText||'').split('\\n').map(s=>s.trim()).filter(Boolean);
                const i=t.indexOf('店内推荐');
                if (i < 0) return [];
                const out=[];
                for (let j = i + 1; j < t.length; j++) {
                  if (/元\\s*\\//.test(t[j]) || /^(?:¥\\s*)?(?:面议|电联|详情电话咨询)$/.test(t[j])) out.push(t[Math.max(i + 1, j - 1)]);
                  if (out.length >= 4) break;
                }
                return out;}"""
        )

    def click_action(self, text: str) -> str:
        self.first_visible(self.page.get_by_text(text, exact=True)).click()
        try:
            self.page.wait_for_selector(".n-modal, [role=dialog]", state="visible", timeout=8000)
        except Exception:
            pass
        settle(self.page, timeout=2000)
        return self.page.evaluate(
            """() => (document.querySelector('.n-modal,[role=dialog]')?.innerText || '')"""
        )

    def scroll_width(self) -> dict:
        return self.page.evaluate(
            """() => ({sw: document.documentElement.scrollWidth,
                      cw: document.documentElement.clientWidth})"""
        )

