# -*- coding: utf-8 -*-
"""H5 首页页面对象：只读事实，不做断言（断言一律在 tests/h5/*.py）。

设计要点：
1. 页面同时挂着 PC 与 H5 两套 DOM，PC 那套 0×0 —— 所有查询都先过滤可见元素；
2. H5 不是 window 滚动，而是 `div.h-[calc(100vh-48px)].overflow-y-scroll` 内部容器滚动，
   `window.scrollTo` 无效，必须操作容器 scrollTop；
3. 段落定位不依赖序号（楼层顺序会改），统一按楼层标题文本找最近的 section。
"""
from __future__ import annotations

from playwright.sync_api import Locator, Page

from pages.base import BasePage
from support.ui import settle


VIS_JS = """
const _vis = e => {const b = e.getBoundingClientRect(); return b.width > 0 && b.height > 0;};
const _box = e => {const b = e.getBoundingClientRect();
  return [Math.round(b.width), Math.round(b.height), Math.round(b.top + (e.ownerDocument.defaultView.scrollY)), Math.round(b.left)];};
const _txt = e => (e.innerText || '').trim().replace(/\\n+/g, '|');
"""

SCROLLER_JS = """
() => {const list = [...document.querySelectorAll('*')].filter(e => {
    const cs = getComputedStyle(e);
    return /(auto|scroll)/.test(cs.overflowY) && e.scrollHeight > e.clientHeight + 50;});
  const el = list[0];
  return el ? {found: true, scrollHeight: el.scrollHeight, clientHeight: el.clientHeight,
               scrollTop: el.scrollTop, cls: (el.className || '').toString().slice(0, 60),
               count: list.length}
            : {found: false, count: 0, windowScrollY: window.scrollY,
               docH: document.documentElement.scrollHeight, innerH: innerHeight};}
"""


class H5Home(BasePage):
    """H5 首页页面级对象；页面生命周期走 BasePage，组件能力不再借用 BaseComponent。"""

    route = "/"

    def __init__(self, page: Page, site: str = "home_h5") -> None:
        super().__init__(page, cfg={"selector": "main"}, site=site)

    @property
    def root(self) -> Locator:
        return self.page.locator("main").first

    def wait_for_root(self, timeout: int = 25000) -> "H5Home":
        self.root.wait_for(state="visible", timeout=timeout)
        return self

    # ---------------- 基础 ----------------
    def ready(self) -> "H5Home":
        self.wait_for_root(25000)
        # 首页楼层与首屏文案挂载完成后再做布局稳定判定，替代固定 1.5s。
        try:
            self.page.wait_for_function(
                "() => document.querySelectorAll('main section').length >= 5"
                " && (document.body.innerText || '').trim().length > 1500",
                timeout=10000,
            )
        except Exception:
            pass
        settle(self.page, timeout=3000)
        return self

    def scroll_state(self) -> dict:
        state = self.page.evaluate(SCROLLER_JS)
        if state.get("found"):
            state["max"] = max(0, state["scrollHeight"] - state["clientHeight"])
        return state

    def scroll_to(self, y: int) -> dict:
        return self.page.evaluate(
            """(y) => {const list = [...document.querySelectorAll('*')].filter(e => {
                 const cs = getComputedStyle(e);
                 return /(auto|scroll)/.test(cs.overflowY) && e.scrollHeight > e.clientHeight + 50;});
               const el = list[0]; if (!el) return {found: false};
               el.scrollTop = y; return {found: true, scrollTop: el.scrollTop, max: el.scrollHeight - el.clientHeight};}""",
            y,
        )

    def scroll_to_section(self, title: str) -> dict:
        """把含指定标题的楼层滚到视口内，返回该楼层的位置信息"""
        return self.page.evaluate(
            VIS_JS + """
            (title) => {
              const secs = [...document.querySelectorAll('section')].filter(_vis);
              const sec = secs.find(s => _txt(s).includes(title));
              if (!sec) return {found: false};
              sec.scrollIntoView({block: 'start'});
              const list = [...document.querySelectorAll('*')].filter(e => {
                const cs = getComputedStyle(e);
                return /(auto|scroll)/.test(cs.overflowY) && e.scrollHeight > e.clientHeight + 50;});
              return {found: true, box: _box(sec), scrollTop: list[0] ? list[0].scrollTop : null};
            }""",
            title,
        )

    def scroll_bottom(self) -> dict:
        return self.page.evaluate(
            """() => {const list = [...document.querySelectorAll('*')].filter(e => {
                 const cs = getComputedStyle(e);
                 return /(auto|scroll)/.test(cs.overflowY) && e.scrollHeight > e.clientHeight + 50;});
               const el = list[0]; if (!el) return {found: false};
               el.scrollTop = el.scrollHeight;
               return {found: true, scrollTop: el.scrollTop, max: el.scrollHeight - el.clientHeight};}"""
        )

    def scroll_until_bottom(self, max_steps: int = 16) -> dict:
        """按视口高度分段触底，给懒加载留出触发窗口。

        不能直接 `scrollTop = scrollHeight`：那样第一次就到底，max_steps 形同虚设，
        懒加载区块也没有机会在中间位置触发。这里每次前进约 0.8 个视口，逐步 settle。
        """
        state = self.scroll_state()
        if not state.get("found"):
            return state

        for _ in range(max_steps):
            if state["scrollTop"] >= state["max"] - 4:
                return state
            step = max(int(state["clientHeight"] * 0.8), 160)
            next_y = min(state["scrollTop"] + step, state["max"])
            self.scroll_to(next_y)
            state = self.scroll_state()
            if not state.get("found"):
                return state
            settle(self.page, timeout=500)
        return state

    # ---------------- 顶部区 ----------------
    def top_bar(self) -> dict:
        return self.page.evaluate(
            VIS_JS + """
            () => {
              // 登录/注册在滚动容器之外（顶部 48px 条），必须扫 body 而不是 main
              const leaves = [...document.querySelectorAll('body *')].filter(e => _vis(e) && e.children.length === 0);
              const one = re => leaves.filter(e => re.test(_txt(e))).map(e => ({t: _txt(e), tag: e.tagName, box: _box(e)}));
              const h1 = [...document.querySelectorAll('h1')].map(e => ({t: _txt(e), box: _box(e),
                 cls: (e.className || '').toString(), visible: _vis(e)}));
              return {login: one(/^登录$/), register: one(/^注册$/), h1,
                      h1_texts: [...new Set(h1.map(h => h.t))],
                      pc_nav: [...document.querySelectorAll('nav.pc-navbar, header.pc-navbar')].length,
                      floor_nav: [...document.querySelectorAll('nav.floor-nav')].filter(_vis).length,
                      width: innerWidth};
            }"""
        )

    # ---------------- 轮播 ----------------
    def banner(self) -> dict:
        return self.page.evaluate(
            VIS_JS + """
            () => {
              const sec = [...document.querySelectorAll('main > section')].filter(_vis)[0];
              if (!sec) return {found: false};
              const imgs = [...sec.querySelectorAll('img')].filter(_vis);
              const indicator = [...sec.querySelectorAll('*')].filter(e => _vis(e) && e.children.length === 0
                  && /^\\d+\\s*\\/\\s*\\d+$/.test(_txt(e))).map(e => ({t: _txt(e), box: _box(e)}));
              return {found: true, box: _box(sec), img_count: imgs.length,
                      unique: [...new Set(imgs.map(i => i.currentSrc))].length,
                      imgs: imgs.slice(0, 6).map(i => ({fit: getComputedStyle(i).objectFit,
                          nat: [i.naturalWidth, i.naturalHeight], box: _box(i)})),
                      indicator,
                      has_btn: [...sec.querySelectorAll('button')].length};
            }"""
        )

    # ---------------- 快捷入口 ----------------
    def quick_actions(self) -> list[dict]:
        return self.page.evaluate(
            VIS_JS + """
            () => [...document.querySelectorAll('main nav button, main nav a')]
              .filter(e => _vis(e) && /^(发布需求|发布供给|求购询价|建造申报)$/.test(_txt(e)))
              .map(e => ({t: _txt(e), box: _box(e), tag: e.tagName}));"""
        )

    # ---------------- 平台指标 ----------------
    def metrics(self) -> dict:
        return self.page.evaluate(
            VIS_JS + """
            () => {
              const sec = [...document.querySelectorAll('section')].filter(_vis)
                  .find(s => _txt(s).includes('智建生态'));
              if (!sec) return {found: false};
              const labels = ['平台入驻企业', '在架商品SKU', '入库劳务人员', '累计成交订单', '平台AI工具', '生态合作伙伴'];
              const cards = [...sec.querySelectorAll('div')].filter(e => _vis(e) && e.children.length <= 2
                  && labels.some(l => _txt(e).includes(l)) && _txt(e).length < 40);
              const uniq = [];
              cards.forEach(c => {if (!uniq.some(u => u.contains(c))) uniq.push(c);});
              return {found: true, box: _box(sec), title: _txt(sec).split('|')[0],
                      items: uniq.map(c => ({t: _txt(c), box: _box(c)})),
                      leaf_texts: [...sec.querySelectorAll('*')].filter(e => _vis(e) && e.children.length === 0)
                          .map(e => _txt(e)).slice(0, 20)};
            }"""
        )

    # ---------------- 通用楼层 ----------------
    def section(self, title: str) -> dict:
        return self.page.evaluate(
            VIS_JS + """
            (title) => {
              const sec = [...document.querySelectorAll('section')].filter(_vis)
                  .find(s => _txt(s).includes(title));
              if (!sec) return {found: false};
              const leaves = [...sec.querySelectorAll('*')].filter(e => _vis(e) && e.children.length === 0);
              return {found: true, box: _box(sec), text: _txt(sec).slice(0, 400),
                      leaves: leaves.map(e => ({t: _txt(e), tag: e.tagName, box: _box(e)})).slice(0, 60),
                      buttons: [...sec.querySelectorAll('button')].filter(_vis)
                          .map(e => ({t: _txt(e).slice(0, 40), box: _box(e)})).slice(0, 24),
                      links: [...sec.querySelectorAll('a')].filter(_vis)
                          .map(e => ({t: _txt(e).slice(0, 30), href: e.getAttribute('href'), box: _box(e)})).slice(0, 24)};
            }""",
            title,
        )

    # ---------------- 供需对接 ----------------
    def supply(self) -> dict:
        return self.page.evaluate(
            VIS_JS + """
            () => {
              const sec = [...document.querySelectorAll('section')].filter(_vis)
                  .find(s => _txt(s).includes('产业链供需对接'));
              if (!sec) return {found: false};
              const groups = ['建筑建材', '机械设备', '劳务用工', '产业需求'];
              const tags = ['建筑钢材', '水泥混凝土', '装饰装修材料', '塔式起重机', '智能设备', '土方机械',
                            '劳务用工', '工程管理', '人机协同班组', '建筑建材需求', '机械设备需求', '劳务用工需求'];
              const articles = [...sec.querySelectorAll('article')].filter(_vis)
                  .map(a => ({t: _txt(a).slice(0, 60), box: _box(a),
                              title: (_txt(a).split('|')[0] || '').trim()}));
              const btn = [...sec.querySelectorAll('button')].filter(_vis);
              const tagEls = btn.filter(e => tags.includes(_txt(e)))
                  .map(e => ({t: _txt(e), box: _box(e)}));
              const groupEls = articles.map(a => ({t: a.title, box: a.box}));
              const featured = btn.filter(e => {const b = e.getBoundingClientRect();
                  return b.width >= 140 && b.width <= 160 && b.height > 150;})
                  .map(e => ({t: _txt(e).slice(0, 60), box: _box(e),
                              img: !!e.querySelector('img')}));
              const stats = [...sec.querySelectorAll('dl')].filter(_vis).flatMap(dl =>
                  [...dl.querySelectorAll('*')].filter(e => _vis(e) && e.children.length === 0)
                    .map(e => ({t: _txt(e), tag: e.tagName, box: _box(e)})));
              const links = [...sec.querySelectorAll('a')].filter(_vis)
                  .map(e => ({t: _txt(e), href: e.getAttribute('href'), box: _box(e)}));
              return {found: true, box: _box(sec), articles, tags: tagEls, groups: groupEls,
                      featured, stats, links, text: _txt(sec).slice(0, 200)};
            }"""
        )

    # ---------------- 智能建造 ----------------
    def smart(self) -> dict:
        return self.page.evaluate(
            VIS_JS + """
            () => {
              const sec = [...document.querySelectorAll('section')].filter(_vis)
                  .find(s => _txt(s).includes('智能建造') && _txt(s).includes('优质项目'));
              if (!sec) return {found: false};
              const leaves = [...sec.querySelectorAll('*')].filter(e => _vis(e) && e.children.length === 0);
              const nums = leaves.filter(e => /^[\\d,]+$/.test(_txt(e))).map(e => ({t: _txt(e), box: _box(e)}));
              return {found: true, box: _box(sec), text: _txt(sec).slice(0, 300), nums,
                      links: [...sec.querySelectorAll('a')].filter(_vis)
                          .map(e => ({t: _txt(e).slice(0, 26), href: e.getAttribute('href'), box: _box(e)})),
                      buttons: [...sec.querySelectorAll('button')].filter(_vis)
                          .map(e => ({t: _txt(e).slice(0, 26), box: _box(e)}))};
            }"""
        )

    # ---------------- 公共信息 ----------------
    def public(self) -> dict:
        return self.page.evaluate(
            VIS_JS + """
            () => {
              const sec = [...document.querySelectorAll('section')].filter(_vis)
                  .find(s => _txt(s).includes('公共信息服务'));
              if (!sec) return {found: false};
              const entries = [...sec.querySelectorAll('a')].filter(_vis)
                  .filter(e => /企业信息查询|造价信息|产业协会|政策法规/.test(_txt(e)))
                  .map(e => ({t: _txt(e).split('|')[0], href: e.getAttribute('href'), box: _box(e)}));
              const bids = [...sec.querySelectorAll('a')].filter(_vis)
                  .filter(e => (e.getAttribute('href') || '').includes('/invitationPitch/detail/10/'))
                  .map(e => ({t: _txt(e).split('|')[0].slice(0, 20), href: e.getAttribute('href'), box: _box(e)}));
              const wins = [...sec.querySelectorAll('a')].filter(_vis)
                  .filter(e => (e.getAttribute('href') || '').includes('/invitationPitch/detail/20/')).length;
              const heads = [...sec.querySelectorAll('*')].filter(e => _vis(e) && e.children.length === 0
                  && /中标信息公示|投标信息/.test(_txt(e))).map(e => ({t: _txt(e), tag: e.tagName}));
              return {found: true, box: _box(sec), entries, bids, wins, heads,
                      text: _txt(sec).slice(0, 200)};
            }"""
        )

    # ---------------- 建筑金融 ----------------
    def finance(self) -> dict:
        return self.page.evaluate(
            VIS_JS + """
            () => {
              const sec = [...document.querySelectorAll('section')].filter(_vis)
                  .find(s => _txt(s).includes('建筑金融服务'));
              if (!sec) return {found: false};
              const actions = [...sec.querySelectorAll('a')].filter(_vis)
                  .map(e => ({t: _txt(e), href: e.getAttribute('href'), box: _box(e)}));
              const cards = [...sec.querySelectorAll('a')].filter(_vis)
                  .filter(e => /^\\/(paymentGuarantee|finance\\/detail)/.test(e.getAttribute('href') || ''))
                  .map(a => {
                    let el = a, card = null;
                    for (let i = 0; i < 6 && el; i++) {
                      el = el.parentElement;
                      if (el && el.getBoundingClientRect().width > 300
                          && el.getBoundingClientRect().height > 100) {card = el; break;}
                    }
                    if (!card) return null;
                    const cb = card.getBoundingClientRect(), ab = a.getBoundingClientRect();
                    const chips = [...card.querySelectorAll('*')].filter(e => {
                        const own = [...e.childNodes].filter(n => n.nodeType === 3 && n.textContent.trim())
                            .map(n => n.textContent.trim()).join('');
                        return own && own.length <= 10 && e.getBoundingClientRect().height <= 34
                            && parseFloat(getComputedStyle(e).fontSize) <= 13 && !a.contains(e);
                      });
                    const lines = (_txt(card) || '').split('|').filter(Boolean);
                    return {title: (lines[0] || '').trim(), lines: lines.length,
                            desc: (lines[1] || '').trim(),
                            chips: chips.map(c => _txt(c)),
                            btn: (_txt(a) || '').trim(), href: a.getAttribute('href'),
                            w: Math.round(cb.width), h: Math.round(cb.height),
                            top: Math.round(cb.top + scrollY), left: Math.round(cb.left),
                            btn_bottom: Math.round(ab.bottom), card_bottom: Math.round(cb.bottom)};
                  }).filter(Boolean);
              return {found: true, box: _box(sec), actions, cards, card_count: cards.length,
                      text: _txt(sec).slice(0, 500)};
            }"""
        )

    # ---------------- 产业政策 ----------------
    def policy(self) -> dict:
        return self.page.evaluate(
            VIS_JS + """
            () => {
              const sec = [...document.querySelectorAll('section')].filter(_vis)
                  .find(s => _txt(s).includes('产业政策') && _txt(s).includes('政策解读'));
              if (!sec) return {found: false};
              const tabs = [...sec.querySelectorAll('button')].filter(_vis)
                  .filter(e => /^(产业政策|行业动态|政策解读|会展活动)$/.test(_txt(e)))
                  .map(e => ({t: _txt(e), box: _box(e)}));
              const items = [...sec.querySelectorAll('a')].filter(_vis)
                  .filter(e => /\\/(industryNews|exhibitionActivity)\\/detail\\//.test(e.getAttribute('href') || ''))
                  .map(e => ({t: _txt(e).split('|')[0].slice(0, 24), href: e.getAttribute('href'), box: _box(e)}));
              const more = [...sec.querySelectorAll('a, button')].filter(_vis)
                  .filter(e => /更多/.test(_txt(e))).map(e => ({t: _txt(e), href: e.getAttribute('href'), box: _box(e)}));
              return {found: true, box: _box(sec), tabs, items, more, text: _txt(sec).slice(0, 160)};
            }"""
        )

    # ---------------- 友情链接 / 页脚 ----------------
    def partners(self) -> dict:
        return self.page.evaluate(
            VIS_JS + """
            () => {
              const sec = [...document.querySelectorAll('section')].filter(_vis)
                  .find(s => _txt(s).includes('友情链接'));
              if (!sec) return {found: false};
              const imgs = [...sec.querySelectorAll('img')].filter(_vis)
                  .map(e => ({alt: e.alt || '', box: _box(e), src: (e.currentSrc || '').split('/').pop(),
                              complete: e.complete, natural: [e.naturalWidth, e.naturalHeight]}));
              return {found: true, box: _box(sec), count: imgs.length, imgs: imgs.slice(0, 14)};
            }"""
        )

    def footer(self) -> dict:
        return self.page.evaluate(
            VIS_JS + """
            () => {
              const f = [...document.querySelectorAll('footer')].filter(_vis)[0];
              if (!f) return {found: false};
              const leaves = [...f.querySelectorAll('*')].filter(e => _vis(e) && e.children.length === 0)
                  .map(e => ({t: _txt(e), tag: e.tagName, href: e.getAttribute('href'), box: _box(e)}));
              const cs = getComputedStyle(f);
              return {found: true, box: _box(f), leaves, padding_bottom: cs.paddingBottom,
                      text: _txt(f).slice(0, 400),
                      tel_links: [...f.querySelectorAll('a[href^="tel:"]')].length};
            }"""
        )

    # ---------------- 悬浮条 ----------------
    def floating(self) -> dict:
        return self.page.evaluate(
            VIS_JS + """
            () => {
              const box = [...document.querySelectorAll('div')].filter(e => _vis(e)
                  && getComputedStyle(e).position === 'fixed'
                  && e.querySelector('button')).map(e => ({cls: (e.className || '').toString().slice(0, 40),
                      box: _box(e),
                      buttons: [...e.querySelectorAll('button')].filter(_vis)
                          .map(b => ({aria: b.getAttribute('aria-label'),
                                      t: (b.innerText || '').trim(),
                                      box: _box(b),
                                      cs: getComputedStyle(b).position}))}));
              return {found: box.length > 0, rails: box};
            }"""
        )

    def overlay(self) -> dict:
        return self.page.evaluate(
            VIS_JS + """
            () => ({modals: [...document.querySelectorAll('.n-modal, .n-dialog, .n-drawer, .n-popover')]
                        .filter(_vis).map(e => ({t: _txt(e).slice(0, 40)})),
                    mask: document.querySelectorAll('.n-modal-mask').length});"""
        )

    def overflow_probe(self) -> dict:
        return self.page.evaluate(
            VIS_JS + """
            () => {
              const w = innerWidth;
              const clipped = (e) => {let p = e.parentElement;
                while (p && p !== document.body) {
                  const cs = getComputedStyle(p);
                  if (/(hidden|clip|auto|scroll)/.test(cs.overflowX) && p.getBoundingClientRect().width <= w + 1) return true;
                  p = p.parentElement;}
                return false;};
              const over = [...document.querySelectorAll('main *')].filter(e => _vis(e)
                  && e.getBoundingClientRect().right > w + 1 && !clipped(e)).slice(0, 8)
                  .map(e => ({tag: e.tagName, c: (e.className || '').toString().slice(0, 40),
                              right: Math.round(e.getBoundingClientRect().right)}));
              return {scrollWidth: document.documentElement.scrollWidth, innerWidth: w, over};
            }"""
        )

    def texts(self, keys: list[str]) -> dict:
        """在可见区域内找这些文案是否出现，返回 {key: 命中次数}"""
        return self.page.evaluate(
            VIS_JS + """
            (keys) => {
              const body = [...document.querySelectorAll('main *')].filter(e => _vis(e) && e.children.length === 0)
                  .map(e => _txt(e));
              const out = {};
              keys.forEach(k => {out[k] = body.filter(t => t.includes(k)).length;});
              return out;
            }""",
            keys,
        )
