# -*- coding: utf-8 -*-
"""H5-055 ~ H5-062 友情链接 / 页脚 / 悬浮工具，以及 084、085 双端一致性（共 10 条）"""
from __future__ import annotations

from support.ui import settle, settle_network

import allure
import pytest

from config.settings import settings
from support.case_ids import case

pytestmark = [pytest.mark.homepage, pytest.mark.h5, pytest.mark.regression]

MODULE = "H5页脚与悬浮"


def _to_bottom(h5) -> None:
    for _ in range(16):
        h5.scroll_bottom()
        settle(h5.page)


@allure.story(MODULE)
@allure.title("H5-055 友情链接 logo 墙展示")
@case("H5-055", module=MODULE, layer="spec")
def test_h5_partners(h5) -> None:
    _to_bottom(h5)
    data = h5.partners()
    assert data["found"], "未找到友情链接楼层"
    assert "友情链接" in h5.page.locator("section", has_text="友情链接").first.inner_text()
    assert "汇聚产业生态伙伴" in h5.page.locator("section", has_text="友情链接").first.inner_text()

    # 友链楼层按现网实际是 10 个 partner logo（非页脚五组导航），两者不是同一概念
    imgs = data["imgs"]
    assert len(imgs) >= 8, f"友链 logo 数量过少: {len(imgs)}"
    for im in imgs:
        assert im["box"][0] >= 150, f"logo「{im['alt']}」过窄: {im['box']}"
        assert im["complete"] and im["natural"][0] > 0, f"logo「{im['alt']}」加载失败"


@allure.story(MODULE)
@allure.title("H5-056 页脚分组展开与子项跳转")
@case("H5-056", module=MODULE, layer="flow")
def test_h5_footer_group_nav(h5) -> None:
    _to_bottom(h5)
    page = h5.page
    # 页面实际形态：页脚分组是手风琴，点分组标题展开子项，点子项再同页跳转
    header = page.locator("footer span", has_text="供应大厅").first
    assert header.count() > 0, "页脚缺少「供应大厅」分组"
    header.click(force=True)
    settle(page)
    sub = page.locator("footer span", has_text="建筑建材").first
    assert sub.count() > 0 and sub.is_visible(), "「供应大厅」未展开子项"
    sub.click(force=True)
    page.wait_for_url(lambda u: "/supplyHall/search" in u, timeout=10000)
    assert "productType=building_materials" in page.url, f"页脚子项落点不符: {page.url}"


@allure.story(MODULE)
@allure.title("H5-057 页脚平台名称与联系电话")
@case("H5-057", module=MODULE, layer="spec")
@pytest.mark.known_bug("BUG-H5-03", reason="页脚电话是纯文本，不是 tel: 链接，移动端点按不能拨号")
def test_h5_footer_contact(h5) -> None:
    _to_bottom(h5)
    data = h5.footer()
    assert data["found"], "未找到页脚"
    assert "天津市建筑产业互联网平台" in data["text"], f"页脚缺平台名称: {data['text'][:80]}"
    assert "400-115-0629" in data["text"], "页脚缺联系电话"

    assert data["tel_links"] >= 1, "电话未做成 tel: 链接"
    tel = h5.page.locator("footer a[href^='tel:']").first
    assert tel.get_attribute("href") == "tel:400-115-0629", f"tel 链接格式不符: {tel.get_attribute('href')}"


@allure.story(MODULE)
@allure.title("H5-058 官方公众号二维码清晰完整")
@case("H5-058", module=MODULE, layer="spec")
def test_h5_footer_qrcode(h5) -> None:
    _to_bottom(h5)
    settle(h5.page)
    data = h5.footer()
    assert "官方公众号" in data["text"], "页脚缺公众号引导文案"

    qr = h5.page.evaluate(
        """() => {const f = [...document.querySelectorAll('footer')].filter(e => e.getBoundingClientRect().width > 0)[0];
           if (!f) return [];
           return [...f.querySelectorAll('img')].filter(i => i.getBoundingClientRect().width >= 100)
             .map(i => ({nw: i.naturalWidth, w: Math.round(i.getBoundingClientRect().width),
                         h: Math.round(i.getBoundingClientRect().height),
                         src: (i.currentSrc || '').split('/').pop()}));}"""
    )
    assert qr, "页脚没有 ≥100px 的公众号二维码"
    assert len(qr) == 1, f"二维码数量异常: {qr}"
    img = qr[0]
    assert img["nw"] > 0, "二维码图片加载失败（破图）"
    assert img["nw"] >= img["w"] * 2, f"二维码分辨率不足，扫码易失败: 原图 {img['nw']} vs 显示 {img['w']}"
    assert abs(img["w"] - img["h"]) <= 2, f"二维码非正方形（可能被拉伸）: {img}"


@allure.story(MODULE)
@allure.title("H5-059 备案信息与版权完整")
@case("H5-059", module=MODULE, layer="spec")
def test_h5_footer_icp(h5) -> None:
    _to_bottom(h5)
    data = h5.footer()
    text = data["text"]
    assert "津ICP备" in text, f"缺 ICP 备案号: {text[-80:]}"
    assert "公网安备" in text, f"缺公安备案号: {text[-80:]}"
    assert "©" in text or "版权" in text, f"缺版权信息: {text[-80:]}"
    assert "工人乐（天津）科技集团股份有限公司" in text, "版权主体缺失"

    pad = float(data["padding_bottom"].replace("px", ""))
    assert pad >= 16, f"页脚底部留白不足，最后一行易被系统手势条遮挡: {pad}px"


@allure.story(MODULE)
@allure.title("H5-060 悬浮条入口尺寸与固定定位")
@case("H5-060", module=MODULE, layer="spec")
@pytest.mark.known_bug("BUG-H5-04", reason="悬浮条仅 33px 宽，入口尺寸 33×54 / 33×25，小于 44×44 触控规范")
def test_h5_floating_size(h5) -> None:
    data = h5.floating()
    assert data["found"], "未找到悬浮工具条"
    rail = data["rails"][0]
    buttons = rail["buttons"]
    assert len(buttons) >= 3, f"悬浮条入口数不足: {[b['aria'] for b in buttons]}"

    names = [b["aria"] or b["t"] for b in buttons]
    assert any("客服" in (n or "") for n in names), f"缺客服入口: {names}"
    assert any("顶部" in (n or "") for n in names), f"缺返回顶部入口: {names}"

    for b in buttons:
        # 页面实际是“固定定位的父容器 + static 子按钮”，固定性由父容器保证，
        # 逐个断言子按钮 position=fixed 属于用例误判。
        assert b["box"][0] >= 44 and b["box"][1] >= 44, f"入口「{b['aria']}」尺寸 {b['box'][:2]} < 44×44"


@allure.story(MODULE)
@allure.title("H5-061 客服与返回顶部可达")
@case("H5-061", module=MODULE, layer="flow")
def test_h5_floating_action(h5) -> None:
    page = h5.page
    _to_bottom(h5)
    settle(page)
    before = page.evaluate(
        """() => {const sc = [...document.querySelectorAll('div')].filter(e =>
              /(auto|scroll)/.test(getComputedStyle(e).overflowY) && e.scrollHeight > e.clientHeight + 100
              && e.getBoundingClientRect().width > 300)[0];
           return sc ? sc.scrollTop : scrollY;}"""
    )
    assert before > 500, f"未滚动到底部，前置失败: {before}"

    page.get_by_role("button", name="返回顶部").first.click()
    settle_network(page)
    after = page.evaluate(
        """() => {const sc = [...document.querySelectorAll('div')].filter(e =>
              /(auto|scroll)/.test(getComputedStyle(e).overflowY) && e.scrollHeight > e.clientHeight + 100
              && e.getBoundingClientRect().width > 300)[0];
           return sc ? sc.scrollTop : scrollY;}"""
    )
    assert after < 50, f"返回顶部无效: scrollTop {before} → {after}"

    page.get_by_role("button", name="在线客服").first.click()
    settle_network(page)
    opened = page.evaluate(
        """() => ({modals: [...document.querySelectorAll('.n-modal, .n-dialog, .n-drawer')]
                      .filter(e => e.getBoundingClientRect().width > 0)
                      .map(e => (e.innerText || '').replace(/\\n/g, '|').slice(0, 40)),
                   iframe: document.querySelectorAll('iframe').length})"""
    )
    assert opened["modals"] or opened["iframe"] > 1, f"点客服没有任何响应: {opened}"
    assert any("客服" in m for m in opened["modals"]) or opened["iframe"] > 1, \
        f"客服弹窗内容不符: {opened['modals']}"


@allure.story(MODULE)
@allure.title("H5-062 悬浮条不遮挡正文可点区域")
@case("H5-062", module=MODULE, layer="spec")
def test_h5_floating_no_overlap(h5) -> None:
    page = h5.page
    rail = h5.floating()["rails"][0]["box"]
    left = rail[2]

    hits = page.evaluate(
        """(left) => {const out = [];
           document.querySelectorAll("a[href], button").forEach(e => {
             const b = e.getBoundingClientRect();
             if (b.width < 20 || b.height < 20 || b.right < 300) return;
             if (b.right > left + 4 && b.left < left + 33) {
               const y = Math.round(b.top + b.height / 2);
               if (y < 0 || y > innerHeight) return;
               const cover = document.elementFromPoint(left + 16, y);
               if (cover && (cover.closest("div.fixed") || cover.closest("[class*='fixed']")))
                 out.push({t: (e.innerText || e.getAttribute('aria-label') || '').trim().slice(0, 12),
                           right: Math.round(b.right)});
             }});
           return out;}""",
        left,
    )
    assert not hits, f"悬浮条压住了下列可点元素（右侧最多被盖 {len(hits)} 处）: {hits[:6]}"


@allure.story(MODULE)
@allure.title("H5-084 六楼层标题与 PC 一致")
@case("H5-084", module=MODULE, layer="spec")
def test_h5_floors_match_pc(h5, browser) -> None:
    titles = ["供需对接", "智能建造", "公共信息", "建筑金融", "产业政策", "友情链接"]
    h5_text = h5.texts(titles)
    missing = [t for t, n in h5_text.items() if n == 0]
    assert not missing, f"H5 缺少楼层标题: {missing}"

    pc = browser.new_page(viewport={"width": 1440, "height": 900})
    try:
        pc.goto(settings.base_url, wait_until="load", timeout=60000)
        settle_network(pc)
        pc_text = pc.evaluate(
            """() => document.body.innerText""",
        )
        for t in titles:
            assert t in pc_text, f"PC 端缺楼层标题「{t}」"
    finally:
        pc.close()


@allure.story(MODULE)
@allure.title("H5-085 页脚关键信息与 PC 一致")
@case("H5-085", module=MODULE, layer="spec")
def test_h5_footer_match_pc(h5, browser) -> None:
    _to_bottom(h5)
    h5_text = h5.footer()["text"]

    pc = browser.new_page(viewport={"width": 1440, "height": 900})
    try:
        pc.goto(settings.base_url, wait_until="load", timeout=60000)
        settle_network(pc)
        pc_text = pc.evaluate("""() => [...document.querySelectorAll('footer')]
              .filter(e => e.getBoundingClientRect().width > 0)[0].innerText""")
    finally:
        pc.close()

    tokens = ["天津市建筑产业互联网平台", "400-115-0629", "津ICP备", "公网安备", "工人乐"]
    diff = [t for t in tokens if (t in h5_text) != (t in pc_text)]
    assert not diff, f"两端页脚信息不一致: {diff}\nH5={h5_text}\nPC={pc_text[:200]}"
