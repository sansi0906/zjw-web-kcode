# -*- coding: utf-8 -*-
"""智能建造（H5，iPhone 12 390×844）组件层：只读事实，不做断言。

实测要点（2026-12-07）：
- H5 与 PC 共用同一套区块组件，只做了缩放，没有做移动端重排；
- 项目卡 3 张，191×152，装在 609px 宽的横向容器里，390 视口需横滑；
- 页面整体 scrollWidth=1200（PC 宽度）→ 横向溢出，标题与卡片右侧被裁（BUG-IC-01）；
- 申报区与 PC 同占位素材（BUG-IC-02）；
- 顶部为「登录 / 注册」文字入口，无底部 tabbar。
"""
from __future__ import annotations

from playwright.sync_api import Page, TimeoutError as PWTimeout

from support import registry
from support.ui import settle, wait_until

SITE = "intelligent_construction_h5"


class H5ICBase:
    def __init__(self, page: Page, site: str = SITE) -> None:
        self.page = page
        self.site = site
        self.cfg = registry.site(site)

    def visible(self, locator):
        for i in range(locator.count()):
            if locator.nth(i).is_visible():
                return locator.nth(i)
        return locator.first

    def text(self) -> str:
        return self.page.locator("body").inner_text()

    def overflow(self) -> tuple[int, int]:
        return self.page.evaluate(
            "() => [document.documentElement.scrollWidth, document.documentElement.clientWidth]")


class H5ICPage(H5ICBase):
    def ready(self) -> "H5ICPage":
        self.page.wait_for_function(
            "() => document.body.innerText.includes('智能建造示范项目')", timeout=20000)
        return self

    def auth_entries(self) -> list[str]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('div,span,a')]
               .filter(e => e.children.length === 0 && ['登录','注册'].includes((e.textContent||'').trim()))
               .filter(e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; })
               .map(e => e.textContent.trim())""")

    def hero_title(self) -> str:
        """移动端会把标题拆行，比较时去掉空白"""
        kw = self.cfg["hero_title"].replace(" ", "")
        flat = "".join(self.text().split())
        return self.cfg["hero_title"] if kw in flat else ""

    def apply(self) -> dict:
        """申报区：与 PC 同样先滚到区块触发懒加载，图片未就绪时重试"""
        kw = self.cfg["apply_title"]
        js = """(kw) => {
          const t = [...document.querySelectorAll('div,span,h2,h3')]
            .filter(e => (e.textContent||'').includes(kw))
            .sort((a, b) => a.textContent.length - b.textContent.length)[0];
          if (!t) return {};
          let sec = t.parentElement;
          while (sec && !sec.querySelector('img')) sec = sec.parentElement;
          if (!sec) return {text: t.textContent.trim(), img: null};
          const img = sec.querySelector('img');
          return {text: (sec.innerText||'').replace(/\\n+/g, ' ').trim(),
                  img: img ? {w: img.naturalWidth, complete: img.complete} : null};
        }"""
        self.page.evaluate(
            """(kw) => {
              const t = [...document.querySelectorAll('div,span,h2,h3')]
                .filter(e => (e.textContent||'').includes(kw))
                .sort((a, b) => a.textContent.length - b.textContent.length)[0];
              if (t) t.scrollIntoView({block: 'center'});
            }""", kw)
        data: dict = {}
        for _ in range(10):
            data = self.page.evaluate(js, kw)
            img = (data or {}).get("img") or {}
            if img.get("w") and img.get("complete"):
                return data
            settle(self.page)
        return data

    def project_cards(self) -> list[dict]:
        """只取可见卡片（页面有同内容隐藏副本，尺寸为 0×0），并按标题去重"""
        return self.page.evaluate(
            """() => {
              const seen = new Set();
              return [...document.querySelectorAll('.section-project > div')]
                .filter(c => { const r = c.getBoundingClientRect();
                  return r.width > 0 && r.height > 0; })
                .map(c => { const r = c.getBoundingClientRect();
                  const img = c.querySelector('img');
                  return {title: ((c.innerText||'').trim().split('\\n')[0] || ''),
                          box: [Math.round(r.width), Math.round(r.height)],
                          left: Math.round(r.left),
                          img_w: img ? img.naturalWidth : 0}; })
                .filter(c => { if (!c.title || seen.has(c.title)) return false;
                  seen.add(c.title); return true; });
            }""")

    def project_wrap(self) -> tuple[int, int]:
        """卡片行本身即横向滚动容器（.section-project，overflow-x:scroll）"""
        return self.page.evaluate(
            """() => { const w = document.querySelector('.section-project');
              return w ? [w.scrollWidth, w.clientWidth] : [0, 0]; }""")

    def scroll_projects_to_end(self) -> int:
        return self.page.evaluate(
            """() => { const w = document.querySelector('.section-project');
              if (!w) return -1; w.scrollLeft = w.scrollWidth; return w.scrollLeft; }""")

    def enterprise_image(self) -> dict:
        """示范企业整图：需滚到该区块触发懒加载，未就绪时重试"""
        js = """(kw) => {
          const img = [...document.querySelectorAll('img')].find(i =>
            (i.currentSrc||i.src||'').includes(kw));
          if (!img) return {};
          return {w: img.naturalWidth, complete: img.complete};
        }"""
        data: dict = {}
        for _ in range(6):
            data = self.page.evaluate(js, 'section2')
            if data.get("w"):
                return data
            self.page.evaluate(
                """(kw) => { const img = [...document.querySelectorAll('img')]
                     .find(i => (i.currentSrc||i.src||'').includes(kw));
                   if (img) img.scrollIntoView({block: 'center'}); }""", 'section2')
            settle(self.page)
        return data

    def tech_cards(self) -> list[dict]:
        return self.page.evaluate(
            """(secTitle) => {
              const t = [...document.querySelectorAll('div')].find(e => e.children.length === 0 &&
                (e.textContent||'').trim() === secTitle);
              if (!t) return [];
              const sec = t.closest('section');
              if (!sec) return [];
              const seen = new Set();
              return [...sec.querySelectorAll('div')]
                .filter(e => (e.className||'').toString().includes('rounded-[12px]'))
                .filter(e => { const r = e.getBoundingClientRect();
                  return r.width > 0 && r.height > 0; })
                .map(e => ({title: (e.innerText||'').trim().split('\\n')[0]}))
                .filter(c => { if (!c.title || seen.has(c.title)) return false;
                  seen.add(c.title); return true; });
            }""", "智能建造新技术新产品")

    def click_tech(self, index: int = 0) -> str:
        title = (self.tech_cards() or [{}])[min(index, 5)].get("title", "")
        if not title:
            return ""
        before = len(self.page.context.pages)
        try:
            with self.page.context.expect_page(timeout=6000):
                self.page.locator(f"text={title}").first.click()
        except PWTimeout:
            return ""
        pages = self.page.context.pages
        return pages[-1].url if len(pages) > before else ""

    def tech_target(self, index: int = 0) -> str:
        """拦截 window.open 读取外链目标，避免公众号页面不可达造成假失败。"""
        title = (self.tech_cards() or [{}])[min(index, 5)].get("title", "")
        if not title:
            return ""
        target = self.page.locator(f"text={title}").first
        target.scroll_into_view_if_needed()
        return target.evaluate(
            """el => {
              let url = null;
              const original = window.open;
              window.open = (u) => { url = u; return null; };
              try { el.click(); } finally { window.open = original; }
              return url;
            }"""
        )

    def standards(self) -> list[dict]:
        """只取可见卡片（页面存在隐藏副本）"""
        return self.page.evaluate(
            """() => [...document.querySelectorAll('.n-card')]
              .filter(c => { const r = c.getBoundingClientRect();
                return r.width > 0 && r.height > 0; })
              .map(c => {
                const txt = (c.innerText || '');
                const m = txt.match(/20\\d{2}-\\d{2}-\\d{2}/);
                return {title: txt.split('\\n')[0].trim(), date: m ? m[0] : ''}; })""")

    def pager(self) -> dict:
        """页码按钮里含两个空文本的上一页/下一页按钮，需过滤空文本；H5 还存在隐藏的 PC 副本。"""
        return self.page.evaluate(
            """() => { const p = document.querySelector('.n-pagination');
              if (!p) return {};
              const items = [...p.querySelectorAll('.n-pagination-item')]
                .filter(e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; })
                .filter(e => e.innerText.trim() !== '');
              return {pages: items.map(e => e.innerText.trim()),
                      active: items.filter(e => e.className.includes('active'))
                                   .map(e => e.innerText.trim())}; }""")

    def click_page(self, label: str) -> None:
        """点击分页页码（跳过隐藏副本），等到激活态与列表内容都切换完成。"""
        before = [s["title"] for s in self.standards()]
        js_click = """(label) => {
          const items = [...document.querySelectorAll('.n-pagination-item')]
            .filter(e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; })
            .filter(e => e.innerText.trim() === label);
          if (!items.length) return false;
          items[0].click();
          return true;
        }"""
        if not self.page.evaluate(js_click, label):
            raise AssertionError(f"未找到可见的分页按钮：{label}")
        wait_until(
            lambda: self.pager().get("active") == [label]
            and [s["title"] for s in self.standards()] != before,
            timeout=10000,
            interval=200,
            desc=f"页码 {label} 未激活或标准列表未切换",
        )

    def footer_text(self) -> str:
        return self.page.evaluate(
            """() => { const f = document.querySelector('footer');
              return f ? f.innerText.replace(/\\n+/g,' | ') : ''; }""")
