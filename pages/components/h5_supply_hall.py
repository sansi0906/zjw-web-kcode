# -*- coding: utf-8 -*-
"""供应大厅（H5）组件层：390×844 移动端形态。

与 PC 的差异全部收在这里，用例层不用写 if mobile：
- 商品卡是 button（≈178px 两列），不是 article；
- 同一区块有两份 DOM（供应分类 20 个按钮 / 10 可见，筛选条件 2 个 section），
  所有取元素的方法都会过滤可见节点；
- 详情页是**同页跳转**，不是新标签；
- 首屏入口文案是「发布采购需求 / 求购询价」，没有 PC 的「发布需求」。
"""
from __future__ import annotations

import re
import time
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import Page

from support import registry
from support.ui import click_until_url, settle

SITE = "supply_hall_h5"


class H5SupplyBase:
    def __init__(self, page: Page, site: str = SITE) -> None:
        self.page = page
        self.site = site
        self.cfg = registry.site(site)

    def visible(self, locator):
        for i in range(locator.count()):
            item = locator.nth(i)
            if item.is_visible():
                return item
        return locator.first

    def text(self) -> str:
        return self.page.locator("body").inner_text()

    def scroll_width(self) -> dict:
        return self.page.evaluate(
            """() => ({sw: document.documentElement.scrollWidth,
                      cw: document.documentElement.clientWidth})"""
        )

    def _wait_url_change(self, before: str, timeout: int = 6000) -> str:
        deadline = time.monotonic() + timeout / 1000
        while time.monotonic() < deadline:
            if self.page.url != before:
                return self.page.url
            settle(self.page)
        return self.page.url

    def _wait_query(self, key: str, value: str | None = None, timeout: int = 6000) -> str:
        deadline = time.monotonic() + timeout / 1000
        while time.monotonic() < deadline:
            got = {k: v[0] for k, v in parse_qs(urlparse(self.page.url).query).items()}
            if key in got and (value is None or got[key] == value):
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


class H5SupplyLanding(H5SupplyBase):
    def ready(self) -> "H5SupplyLanding":
        self.page.wait_for_selector("main", state="visible", timeout=20000)
        try:
            self.page.wait_for_function(
                """() => [...document.querySelectorAll("section[aria-label='供应分类']")]
                   .some(s => s.getBoundingClientRect().width > 0)""",
                timeout=10000,
            )
        except Exception:
            pass
        settle(self.page, timeout=2000)
        return self

    def auth_entries(self) -> list[str]:
        got = self.page.evaluate(
            """() => {const vis=e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0;};
              return [...document.querySelectorAll('a,button,div,span')].filter(vis)
                .map(e=>(e.innerText||'').trim()).filter(t=>['登录','注册'].includes(t));}"""
        )
        return list(dict.fromkeys(got))

    def categories(self) -> list[str]:
        return self.page.evaluate(
            """() => {const vis=e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0;};
              const s=[...document.querySelectorAll("section[aria-label='供应分类']")].find(vis);
              if(!s) return [];
              return [...s.querySelectorAll('button')].filter(vis).map(b=>(b.innerText||'').trim()).filter(Boolean);}"""
        )

    def click_category(self, name: str) -> str:
        btn = self.visible(
            self.page.locator("section[aria-label='供应分类'] button").filter(has_text=name)
        )
        click_until_url(self.page, btn, "/supplyHall/search", timeout=8000, desc="H5 供应分类未跳转")
        self._wait_query("category1Id")
        settle(self.page, timeout=2000)
        return self.page.url

    def search_input(self):
        return self.visible(self.page.locator("input[placeholder*='搜索']"))

    def search(self, keyword: str) -> str:
        self.search_input().fill(keyword)
        click_until_url(
            self.page,
            self.visible(self.page.get_by_text("搜索", exact=True)),
            "/supplyHall/search",
            timeout=8000,
            desc="H5 供应大厅搜索未跳转",
        )
        self._wait_query("keyword", keyword)
        settle(self.page)
        settle(self.page, timeout=2000)
        return self.page.url

    def actions(self) -> list[str]:
        """首屏两个发布入口：文案可能带副标题，按「包含」取并去重"""
        got = self.page.evaluate(
            """() => {const vis=e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0;};
              const names=['发布采购需求','求购询价','立即发布'];
              return [...document.querySelectorAll('button,div,a')].filter(vis)
                .map(e=>(e.innerText||'').replace(/\\s+/g,' ').trim())
                .filter(t=>t && names.some(n=>t.includes(n)) && t.length <= 24);}"""
        )
        return list(dict.fromkeys(got))

    def cards(self) -> list[dict]:
        """商品卡 = 含数字价格或文字价格（面议/电联/详情电话咨询）的 button；两列网格，宽约 178"""
        return self.page.evaluate(
            """() => {const vis=e=>{const r=e.getBoundingClientRect();return r.width>2&&r.height>2;};
              const isPrice = x => /元\\s*\\//.test(x||'') || /^(?:¥\\s*)?(?:面议|电联|详情电话咨询)$/.test((x||'').trim());
              return [...document.querySelectorAll('button')].filter(vis).map(b=>{
                  const r=b.getBoundingClientRect();
                  const al=(b.innerText||'').split('\\n').map(x=>x.trim()).filter(Boolean);
                  const price=al.find(isPrice)||'';
                  if(!price) return null;
                  const region=al.find(x=>/省|市|区|县/.test(x)&&!isPrice(x))||'';
                  return {title: al[0]||'', price, region,
                          badges: al.filter(x=>x!==al[0]&&x!==price&&x!==region),
                          width: Math.round(r.width), height: Math.round(r.height),
                          has_img: !!b.querySelector('img')};}).filter(Boolean);}"""
        )

    def open_card(self, index: int = 0) -> str:
        """点商品卡进详情——H5 是同页跳转，点完等 router 真正切到详情路由"""
        card = self.page.locator("button").filter(
            has_text=re.compile(r"元\s*/|面议|电联|详情电话咨询")
        ).nth(index)
        card = self.visible(card)
        card.click()
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            settle(self.page)
            if "/detail/" in self.page.url:
                break
        try:
            self.page.wait_for_function(
                "() => /产品编号/.test(document.body.innerText || '')", timeout=10000
            )
        except Exception:
            pass
        settle(self.page, timeout=2000)
        return self.page.url

    def float_entries(self) -> list[dict]:
        return self.page.evaluate(
            """() => {const vis=e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0;};
              return [...document.querySelectorAll('div,button,a')].filter(vis)
                .filter(e=>['客服','意向','电话'].includes((e.innerText||'').trim()))
                .map(e=>{const r=e.getBoundingClientRect();
                  return {text:(e.innerText||'').trim(), width:Math.round(r.width),
                          height:Math.round(r.height), x:Math.round(r.x)};});}"""
        )


class H5SupplyList(H5SupplyBase):
    def ready(self) -> "H5SupplyList":
        """等列表真正出结果：有商品卡 / 有分页 / 或明确空态，避免并行下只等固定 1.6s。"""
        try:
            self.page.wait_for_function(
                """() => document.querySelector('.n-pagination-item')
                    || [...document.querySelectorAll('button')].some(b => /元\\s*\\//.test(b.innerText || '')
                         || /^(?:¥\\s*)?(?:面议|电联|详情电话咨询)$/.test((b.innerText || '').trim()))
                    || /暂无|没有找到|无数据|空空如也/.test(document.body.innerText || '')""",
                timeout=15000,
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

    def product_types(self) -> list[str]:
        return self.page.evaluate(
            """() => {const vis=e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0;};
              const s=[...document.querySelectorAll("section[aria-label='产品类型与租售状态']")].find(vis);
              return s ? [...s.querySelectorAll('button')].filter(vis)
                .map(b=>(b.innerText||'').trim()).filter(Boolean) : [];}"""
        )

    def set_product_type(self, name: str) -> str:
        sec = self.visible(self.page.locator("section[aria-label='产品类型与租售状态']"))
        key = "rentalStatus" if "出租" in name or "出售" in name else "productType"
        before = {
            k: v[0] for k, v in parse_qs(urlparse(self.page.url).query).items()
        }.get(key)
        sec.locator("button").filter(has_text=name).first.click()
        self._wait_query_change(key, before)
        settle(self.page)
        settle(self.page, timeout=2000)
        return self.page.url

    def filter_text(self) -> str:
        return self.page.evaluate(
            """() => {const vis=e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0;};
              const s=[...document.querySelectorAll("section[aria-label='筛选条件']")].find(vis);
              return s ? (s.innerText||'').replace(/\\n/g,'|') : '';}"""
        )

    def expand(self) -> str:
        self.visible(self.page.get_by_text(self.cfg["list"]["expand_text"], exact=True)).click()
        settle(self.page, timeout=2000)
        return self.filter_text()

    def collapse(self) -> str:
        self.visible(self.page.get_by_text(self.cfg["list"]["collapse_text"], exact=True)).click()
        settle(self.page, timeout=2000)
        return self.filter_text()

    def items(self) -> list[dict]:
        return self.page.evaluate(
            """() => {const vis=e=>{const r=e.getBoundingClientRect();return r.width>2&&r.height>2;};
              const isPrice = x => /元\\s*\\//.test(x) || /^(?:¥\\s*)?(?:面议|电联|详情电话咨询)$/.test((x||'').trim());
              return [...document.querySelectorAll('button')].filter(vis).map(b=>{
                  const al=(b.innerText||'').split('\\n').map(x=>x.trim()).filter(Boolean);
                  const price=al.find(isPrice)||'';
                  if(!price) return null;
                  const region=al.find(x=>/省|市|区|县/.test(x)&&!isPrice(x))||'';
                  return {title: al[0]||'', price, region};}).filter(Boolean);}"""
        )

    def count(self) -> int:
        return len(self.items())

    def pager(self) -> dict:
        return self.page.evaluate(
            """() => {
              const items = [...document.querySelectorAll('.n-pagination-item')];
              const nums = items.filter(e => /^\\d+$/.test((e.innerText || '').trim()));
              const active = items.find(e => (e.className || '').includes('--active'));
              const buttons = items.filter(e => (e.className || '').includes('--button'));
              return {pages: nums.map(e => e.innerText.trim()),
                      active: active ? active.innerText.trim() : '',
                      has_nums: nums.length > 0,
                      buttons: buttons.length};
            }"""
        )

    def goto_page(self, n: int) -> str:
        items = self.page.locator(".n-pagination-item")
        for i in range(items.count()):
            item = items.nth(i)
            if item.inner_text().strip() == str(n) and item.is_visible():
                before = {k: v[0] for k, v in parse_qs(urlparse(self.page.url).query).items()}.get("page")
                item.click()
                self._wait_query_change("page", before)
                settle(self.page)
                settle(self.page, timeout=2000)
                return self.page.url
        raise AssertionError(f"H5 分页找不到页码 {n}")

    def empty(self) -> bool:
        return self.cfg["list"]["empty_text"] in self.text()


class H5SupplyDetail(H5SupplyBase):
    def ready(self) -> "H5SupplyDetail":
        try:
            self.page.wait_for_function(
                "() => /产品编号/.test(document.body.innerText || '')", timeout=10000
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

    def fields(self) -> dict:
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

    def click_action(self, text: str) -> str:
        self.visible(self.page.get_by_text(text, exact=True)).click()
        try:
            self.page.wait_for_selector(".n-modal, [role=dialog]", state="visible", timeout=8000)
        except Exception:
            pass
        settle(self.page, timeout=2000)
        return self.page.evaluate(
            """() => (document.querySelector('.n-modal,[role=dialog]')?.innerText || '')"""
        )
