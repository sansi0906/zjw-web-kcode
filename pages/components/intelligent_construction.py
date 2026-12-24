# -*- coding: utf-8 -*-
"""智能建造（PC）组件层：只读事实，不做断言。

页面对象：
    ICPage          落地页 /intelligentConstruction
    ICMorePage      两个「查看全部」列表页（企业 / 技术产品）
    ICDetailPage    标准详情 /intelligentConstruction/detail/<id>

实测要点（2026-12-07）：
- 标题不是 h1/h2，全是样式化 div，按文案定位最稳；
- 示范项目 3 张卡（376×300，cursor=auto，点击无响应）；
- 示范企业整墙是**一张位图**（_nuxt/section2.webp），15 个 logo 没有独立节点；
- 新技术产品 6 张卡，点击 window.open 到 mp.weixin.qq.com；
- 「查看全部」是 window.open 新标签，不是同页跳转（和供应大厅相反）；
- 标准列表 naive-ui 分页，4 条/页、共 7 条 2 页，第 2 页 3 条；
- 标准详情正文是 10 张长图，没有可读文本正文。
"""
from __future__ import annotations

from playwright.sync_api import Page, TimeoutError as PWTimeout

from support import registry
from support.ui import settle, wait_until, settle_network

SITE = "intelligent_construction_web"


class ICBase:
    def __init__(self, page: Page, site: str = SITE) -> None:
        self.page = page
        self.site = site
        self.cfg = registry.site(site)

    def url(self) -> str:
        return self.page.url

    def text(self) -> str:
        return self.page.locator("body").inner_text()

    def overflow(self) -> tuple[int, int]:
        """(scrollWidth, clientWidth)"""
        return self.page.evaluate(
            "() => [document.documentElement.scrollWidth, document.documentElement.clientWidth]")

    def _open_popup(self, locator) -> str:
        """点一个 window.open 的入口，返回新标签 URL；没有新标签返回空串"""
        before = len(self.page.context.pages)
        try:
            with self.page.context.expect_page(timeout=6000):
                locator.click()
        except PWTimeout:
            return ""
        pages = self.page.context.pages
        if len(pages) <= before:
            return ""
        new = pages[-1]
        new.wait_for_load_state("domcontentloaded", timeout=15000)
        return new.url

    def _click_no_nav(self, locator) -> tuple[bool, int]:
        """点击一个「可能没有跳转」的元素，返回 (是否产生新标签, 点击后标签页数)"""
        before = len(self.page.context.pages)
        try:
            locator.click(timeout=5000)
        except Exception:
            return False, before
        settle_network(self.page)
        return len(self.page.context.pages) > before, len(self.page.context.pages)


class ICPage(ICBase):
    """落地页"""

    def ready(self) -> "ICPage":
        self.page.wait_for_function(
            """() => [...document.querySelectorAll('div')].some(e => e.children.length === 0 &&
               (e.textContent||'').trim() === '智能建造示范项目')""",
            timeout=20000)
        return self

    # ---------- 导航 ----------
    def nav_texts(self) -> list[str]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('header a, header div')]
               .filter(e => e.children.length === 0)
               .map(e => (e.textContent||'').trim())
               .filter(t => t && t.length <= 6)""")

    def active_nav(self) -> str:
        return self.page.evaluate(
            """() => {
              const items = [...document.querySelectorAll('header a, header div')]
                .filter(e => e.children.length === 0 && (e.textContent||'').trim().length <= 6);
              const hit = items.find(e => (e.className||'').toString().includes('is-active'));
              return hit ? hit.textContent.trim() : '';
            }""")

    # ---------- 首屏 ----------
    def hero_title(self) -> str:
        return self.cfg["hero"]["title"] if self.text().find(self.cfg["hero"]["title"]) >= 0 else ""

    def hero_text(self) -> str:
        return self.page.evaluate(
            """(kw) => {
              const el = [...document.querySelectorAll('div,span')]
                .filter(e => e.children.length === 0 && (e.textContent||'').includes(kw))
                .sort((a, b) => a.textContent.length - b.textContent.length)[0];
              return el ? el.textContent.trim() : '';
            }""", self.cfg["hero"]["desc_prefix"])

    def lazy_load(self) -> None:
        """卡片图在首屏以下懒加载：分 4 段滚到底，让图片真正开始下载"""
        for ratio in (0.25, 0.5, 0.75, 1.0):
            self.page.evaluate("(r) => window.scrollTo(0, document.body.scrollHeight * r)", ratio)
            settle(self.page)

    # ---------- 申报区 ----------
    def apply(self) -> dict:
        """申报区：标题+占位图+文案。先滚到该区块触发懒加载，图片未就绪时重试"""
        kw = self.cfg["apply"]["title"]
        js = """(kw) => {
          const t = [...document.querySelectorAll('div,span,h2,h3')]
            .filter(e => (e.textContent||'').includes(kw))
            .sort((a, b) => a.textContent.length - b.textContent.length)[0];
          if (!t) return {};
          let sec = t.parentElement;
          while (sec && !sec.querySelector('img')) sec = sec.parentElement;
          if (!sec) return {title: t.textContent.trim()};
          const img = sec.querySelector('img');
          return {title: t.textContent.trim(),
                  text: (sec.innerText||'').replace(/\\n+/g, ' ').trim(),
                  img: img ? {src: img.currentSrc || img.src, w: img.naturalWidth,
                              h: img.naturalHeight, complete: img.complete} : null};
        }"""
        self.page.evaluate(
            """(kw) => {
              const t = [...document.querySelectorAll('div,span,h2,h3')]
                .filter(e => (e.textContent||'').includes(kw))
                .sort((a, b) => a.textContent.length - b.textContent.length)[0];
              if (t) t.scrollIntoView({block: 'center'});
            }""", kw)
        for _ in range(10):
            data = self.page.evaluate(js, kw)
            img = (data or {}).get("img") or {}
            if img.get("w") and img.get("complete"):
                return data
            settle(self.page)
        return data or {}

    # ---------- 示范项目 ----------
    def project_cards(self) -> list[dict]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('.section-project > div')].map(c => {
              const r = c.getBoundingClientRect();
              const img = c.querySelector('img');
              const leaves = [...c.querySelectorAll('div,span')].filter(e => e.children.length === 0)
                .map(e => (e.textContent||'').trim()).filter(Boolean);
              return {title: leaves[0] || '', leaves,
                      box: [Math.round(r.width), Math.round(r.height)],
                      img_w: img ? img.naturalWidth : 0,
                      cursor: getComputedStyle(c).cursor};
            })""")

    def click_project(self, index: int = 0) -> dict:
        card = self.page.locator(".section-project > div").nth(index)
        card.scroll_into_view_if_needed()
        box = card.bounding_box()
        opened, tabs = self._click_no_nav(card)
        return {"opened_tab": opened, "tabs": tabs, "url": self.page.url,
                "box": [round(box["width"]), round(box["height"])] if box else None}

    # ---------- 示范企业 ----------
    def enterprise_image(self) -> dict:
        return self.page.evaluate(
            """(kw) => {
              const img = [...document.querySelectorAll('img')].find(i =>
                (i.currentSrc||i.src||'').includes(kw));
              if (!img) return {};
              const r = img.getBoundingClientRect();
              return {src: img.currentSrc || img.src, w: img.naturalWidth, h: img.naturalHeight,
                      complete: img.complete, box: [Math.round(r.width), Math.round(r.height)]};
            }""", self.cfg["enterprises"]["bg_image_contains"])

    def view_all(self) -> list[dict]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('button,div,a')]
               .filter(e => (e.textContent||'').trim().startsWith('查看全部') &&
                            (e.className||'').toString().includes('cursor'))
               .map(e => { const r = e.getBoundingClientRect();
                 return {tag: e.tagName, text: e.textContent.trim().slice(0, 10),
                         box: [Math.round(r.width), Math.round(r.height)],
                         cursor: getComputedStyle(e).cursor}; })""")

    def click_view_all(self, index: int = 0) -> str:
        items = self.page.locator("text=查看全部")
        target = None
        for i in range(items.count()):
            if items.nth(i).is_visible():
                if index == 0:
                    target = items.nth(i)
                    break
                index -= 1
        if target is None:
            return ""
        target.scroll_into_view_if_needed()
        return self._open_popup(target)

    # ---------- 新技术新产品 ----------
    def tech_cards(self) -> list[dict]:
        return self.page.evaluate(
            """(secTitle) => {
              const t = [...document.querySelectorAll('div')].find(e => e.children.length === 0 &&
                (e.textContent||'').trim() === secTitle);
              if (!t) return [];
              const sec = t.closest('section');
              if (!sec) return [];
              return [...sec.querySelectorAll('div')]
                .filter(e => e.className.toString().includes('rounded-[12px]') &&
                             e.getBoundingClientRect().height > 200)
                .map(e => { const r = e.getBoundingClientRect();
                  const img = e.querySelector('img');
                  return {title: (e.innerText||'').trim().split('\\n')[0],
                          box: [Math.round(r.width), Math.round(r.height)],
                          img_w: img ? img.naturalWidth : 0,
                          cursor: getComputedStyle(e).cursor}; });
            }""", "智能建造新技术新产品")

    def click_tech(self, index: int = 0) -> str:
        titles = self.cfg["techs"]["titles"]
        target = self.page.locator(f"text={titles[min(index, len(titles) - 1)]}").first
        target.scroll_into_view_if_needed()
        return self._open_popup(target)

    def tech_target(self, index: int = 0) -> str:
        """拦截 window.open 读取外链目标，避免公众号页面不可达造成假失败。"""
        titles = self.cfg["techs"]["titles"]
        target = self.page.locator(f"text={titles[min(index, len(titles) - 1)]}").first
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

    # ---------- 标准列表 ----------
    def standards(self) -> list[dict]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('.n-card')].map(c => {
          const txt = (c.innerText || '').replace(/\\r/g, '');
          const lines = txt.split('\\n').map(s => s.trim()).filter(Boolean);
          const m = txt.match(/20\\d{2}-\\d{2}-\\d{2}/);
          const r = c.getBoundingClientRect();
          return {title: lines[0] || '', date: m ? m[0] : '',
                  summary: lines.slice(1).join(' ').slice(0, 200),
                  h: Math.round(r.height), cursor: getComputedStyle(c).cursor};
        })""")

    def click_std(self, index: int = 0) -> str:
        cards = self.page.locator(".n-card")
        card = cards.nth(index)
        card.scroll_into_view_if_needed()
        return self._open_popup(card)

    # ---------- 分页 ----------
    def pager(self) -> dict:
        return self.page.evaluate(
            """() => {
              const p = document.querySelector('.n-pagination');
              if (!p) return {};
              const all = [...p.querySelectorAll('.n-pagination-item')];
              const items = all.filter(e => e.innerText.trim());
              const buttons = all.filter(e => !e.innerText.trim());
              return {pages: items.map(e => e.innerText.trim()),
                      active: items.filter(e => e.className.includes('active')).map(e => e.innerText.trim()),
                      has_input: !!p.querySelector('input'),
                      next_disabled: buttons.length >= 2 &&
                        buttons[buttons.length - 1].className.includes('disabled')};
            }""")

    def click_page(self, label: str) -> None:
        before = [s["title"] for s in self.standards()]
        self.page.locator(f".n-pagination-item:text-is('{label}')").first.click()
        wait_until(lambda: self.pager().get("active") == [label] and
                   [s["title"] for s in self.standards()] != before,
                   timeout=6000, interval=200, desc=f"页码 {label} 未激活或列表未切换")

    def jump_to(self, n: int) -> None:
        before = [s["title"] for s in self.standards()]
        inp = self.page.locator(".n-pagination input").first
        inp.fill(str(n))
        inp.press("Enter")
        wait_until(lambda: self.pager().get("active") == [str(n)] and
                   [s["title"] for s in self.standards()] != before,
                   timeout=6000, interval=200, desc=f"跳转第 {n} 页未生效")

    def click_next(self) -> None:
        before = self.pager().get("active")
        before_titles = [s["title"] for s in self.standards()]
        items = self.page.locator(".n-pagination-item")
        for i in range(items.count() - 1, -1, -1):
            if not items.nth(i).inner_text().strip():
                items.nth(i).click()
                break
        wait_until(lambda: self.pager().get("active") != before and
                   [s["title"] for s in self.standards()] != before_titles,
                   timeout=6000, interval=200, desc="下一页未切换")

    # ---------- 底部 ----------
    def footer_text(self) -> str:
        return self.page.evaluate(
            """() => { const f = document.querySelector('footer');
              return f ? f.innerText.replace(/\\n+/g,' | ') : ''; }""")


class ICMorePage(ICBase):
    """查看全部列表页（企业 / 技术产品）"""

    def ready(self) -> "ICMorePage":
        self.page.wait_for_function(
            "() => document.querySelector('.n-pagination') !== null", timeout=20000)
        return self

    def crumb(self) -> str:
        return self.page.evaluate(
            """() => { const b = document.querySelector('[class*=breadcrumb]');
              return b ? b.innerText.replace(/\\n+/g,' ') : ''; }""")

    def search_placeholder(self) -> str:
        return self.page.evaluate(
            """() => { const i = document.querySelector('input');
              return i ? (i.getAttribute('placeholder') || '') : ''; }""")

    def items(self) -> list[dict]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('div')]
              .filter(e => (e.className||'').toString().includes('rounded-[12px]') &&
                            e.getBoundingClientRect().height > 200)
              .map(e => { const r = e.getBoundingClientRect();
                return {text: (e.innerText||'').replace(/\\n+/g,'|').slice(0, 60),
                        box: [Math.round(r.width), Math.round(r.height)]}; })""")

    def item_names(self) -> list[str]:
        return [i["text"].split("|")[0].strip() for i in self.items() if i["text"].split("|")[0].strip()]

    def pager_text(self) -> str:
        return self.page.evaluate(
            """() => { const p = document.querySelector('.n-pagination');
              return p ? p.innerText.replace(/\\n/g,' ') : ''; }""")

    def click_first_item(self) -> str:
        names = self.item_names()
        if not names:
            return ""
        return self._open_popup(self.page.locator(f"text={names[0]}").first)

    def click_first_target(self) -> str:
        """拦截 window.open 读取企业外链目标，避免公众号页面不可达造成假失败。"""
        names = self.item_names()
        if not names:
            return ""
        target = self.page.locator(f"text={names[0]}").first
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

    def search(self, kw: str) -> None:
        inp = self.page.locator("input").first
        inp.fill(kw)
        inp.press("Enter")
        settle_network(self.page)


class ICDetailPage(ICBase):
    """标准详情页"""

    def ready(self) -> "ICDetailPage":
        self.page.wait_for_function(
            """() => /20\\d{2}-\\d{2}-\\d{2} \\d{2}:\\d{2}:\\d{2}/.test(document.body.innerText)""",
            timeout=25000)
        return self

    def title(self) -> str:
        return self.page.evaluate(
            """() => {
              const leaves = [...document.querySelectorAll('div,h1,h2,h3,span')]
                .filter(e => e.children.length === 0 && (e.textContent||'').trim().length >= 6);
              const hit = leaves.find(e => parseFloat(getComputedStyle(e).fontSize) >= 20);
              return hit ? hit.textContent.trim() : '';
            }""")

    def date(self) -> str:
        return self.page.evaluate(
            """() => { const m = (document.body.innerText||'').match(/20\\d{2}-\\d{2}-\\d{2} \\d{2}:\\d{2}:\\d{2}/);
              return m ? m[0] : ''; }""")

    def lazy_load(self) -> None:
        """正文是几十张长图，需分段滚到底逐屏触发懒加载，再等全部下载完成"""
        try:
            total = self.page.evaluate("() => document.documentElement.scrollHeight")
            steps = 10
            for i in range(1, steps + 1):
                self.page.evaluate(f"() => window.scrollTo(0, {int(total * i / steps)})")
                settle(self.page)
            self.page.evaluate("() => window.scrollTo(0, document.body.scrollHeight)")
            self.page.wait_for_function(
                """() => [...document.querySelectorAll('img')]
                   .filter(i => i.naturalHeight > 1000).every(i => i.complete)""",
                timeout=15000)
        except Exception:
            pass

    def body_images(self) -> list[dict]:
        """正文长图段：宽度≥1000px 且高宽比>1 的图片（排除 logo、二维码）"""
        return self.page.evaluate(
            """() => [...document.querySelectorAll('img')]
              .filter(i => i.naturalWidth >= 1000 && i.naturalHeight > i.naturalWidth)
              .map(i => { const r = i.getBoundingClientRect();
                return {src: (i.currentSrc||i.src||'').slice(-50), w: i.naturalWidth,
                        h: i.naturalHeight, complete: i.complete,
                        box: [Math.round(r.width), Math.round(r.height)]}; })""")

    def page_height(self) -> int:
        return self.page.evaluate("() => document.documentElement.scrollHeight")

    def overflow(self) -> tuple[int, int]:
        return super().overflow()
