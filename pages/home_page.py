"""
首页 Page Object - 基于改版后实际元素
URL: <TEST_BASE_URL>
"""
from __future__ import annotations

from pages.base_page import BasePage


class HomePage(BasePage):
    """天津市建筑产业互联网平台首页"""

    # ==================== 顶部导航 ====================
    LOGO = "img[src*='logoAndTitle']"
    LOGIN_BTN = "span:has-text('登录')"
    REGISTER_BTN = "span:has-text('注册')"
    NAV_ITEMS = ".header-title a, .nav-cneter a, header a, nav a, .nav a"
    NAV_HOME = "text=首页"
    NAV_SUPPLY_HALL = "text=供应大厅"
    NAV_INTELLIGENT_CONSTRUCTION = "text=智能建造"
    NAV_KEY_PROJECT = "text=重点项目"
    NAV_INDUSTRY_POLICY = "text=产业政策"
    NAV_INDUSTRY_ASSOCIATION = "text=产业协会"
    NAV_ACHIEVEMENT_TRANSFORMATION = "text=成果转化"
    NAV_CLOUD_SERVICE = "text=云服务"

    # 导航 URL 映射（用于跳转验证）
    NAV_ROUTES = {
        "首页": "/",
        "供应大厅": "supplyHall",
        "智能建造": "intelligentConstruction",
        "重点项目": "keyProject",
        "产业政策": "industryNews",
        "产业协会": "industryAssociation",
        "成果转化": "achievementTransformation",
        "云服务": "cloudService",
    }

    # ==================== 搜索栏 ====================
    SEARCH_INPUT = "input[placeholder='请输入您要找的类目、商品或、材料'], input[placeholder*='请输入您要搜索'], input[placeholder*='搜索'], input[type='search']"
    SEARCH_BTN = "button:has-text('搜索'), [class*='search'] button, .search-btn"

    # ==================== 热门搜索 ====================
    HOT_SEARCH_LABEL = "text=热门搜索："
    HOT_SEARCH_BTNS = "button[class*='bg-[#F4F7FF]']"
    # 移动端热门搜索选择器（若页面布局不同）
    HOT_SEARCH_BTNS_MOBILE = "button[class*='bg-[#F4F7FF]'], .hot-search button, [class*='hot-search'] button"

    # ==================== 轮播图 ====================
    CAROUSEL_CONTAINER = ".n-carousel, .banner-carousel"
    CAROUSEL_DOT_ACTIVE = ".banner-dot--active, .n-carousel__dot--active"
    CAROUSEL_DOT = ".banner-dots button, .n-carousel__dot"
    CAROUSEL_IMG = "img[src*='/api/sys/file/pub/download'], .banner-slide img"

    # ==================== 服务链接区 ====================
    SERVICE_STATS = "span[class*='cursor-default'][class*='bg-white/25'][class*='text-[#1653FF]']"
    SERVICE_STATS_NUMBERS = ".max-w-\\[132px\\].overflow-hidden.text-ellipsis.whitespace-nowrap.text-\\[32px\\]"
    SERVICE_STATS_MOBILE = "span[class*='cursor-default'], .stats span, [class*='stats'] span"

    # ==================== 产业服务 ====================
    SECTION_INDUSTRY_SERVICE = "h2:has-text('产业服务')"
    SERVICE_CARDS = "h3:has-text('供应大厅'), h3:has-text('劳务对接'), h3:has-text('AI+工具集'), h3:has-text('金融服务'), h3:has-text('建筑机器人'), h3:has-text('智慧工地')"
    # 移动端产业服务卡片（carousel 形式）
    SERVICE_CARDS_MOBILE = "h3.line-clamp-2, .n-carousel__slide h3, [class*='industry-service'] h3"
    SERVICE_CARD_TITLES = ["供应大厅", "劳务对接", "AI+工具集", "金融服务", "建筑机器人", "智慧工地"]
    DETAIL_BTNS = "button:has-text('了解详情')"

    # ==================== 津筑云商 ====================
    SECTION_TJDIGITAL = "h2:has-text('津筑云商')"
    MERCHANT_TABS = ".merchant-tabs"
    MERCHANT_TAB_ECOLOGY = "text=产业生态全景图"
    MERCHANT_TAB_SERVICE = "text=建筑服务业"
    MERCHANT_TAB_MANUFACTURING = "text=建筑制造业"
    MERCHANT_TAB_CONSTRUCTION = "text=建筑建造业"
    MERCHANT_IMAGES = "img[src*='/20260923/']"

    # ==================== 会展活动 ====================
    SECTION_EXHIBITION = "h2:has-text('会展活动')"
    ACTIVITY_CARDS = "h3[class*='max-h-[56px]']"
    # 移动端活动卡片
    ACTIVITY_CARDS_MOBILE = "h3.line-clamp-2, [class*='exhibition'] h3, [class*='activity'] h3"

    # ==================== 产业需求 ====================
    SECTION_DEMAND = "h2:has-text('产业需求')"
    DEMAND_ITEMS = "h3[class*='h-[44px]'][class*='w-[232px]']"
    # 移动端需求条目选择器
    DEMAND_ITEMS_MOBILE = "h3.line-clamp-2[class*='min-h-[40px]'], [class*='demand'] h3, [class*='industry-demand'] h3"
    VIEW_ALL_DEMAND = "a:has-text('查看全部')"

    # ==================== 产业政策 ====================
    SECTION_POLICY = "h2:has-text('产业政策')"
    POLICY_TABS = "button:has-text('行业动态'), button:has-text('政策资讯'), button:has-text('政策解读')"
    POLICY_TAB_INDUSTRY_NEWS = "text=行业动态"
    POLICY_TAB_POLICY_INFO = "text=政策资讯"
    POLICY_TAB_POLICY_INTERPRETATION = "text=政策解读"
    NEWS_ITEMS = "h3[class*='mt-[26px]']"
    # 移动端政策新闻选择器
    NEWS_ITEMS_MOBILE = "h3.line-clamp-3[class*='h-[60px]'], [class*='policy'] h3, [class*='industry-policy'] h3"
    VIEW_ALL_POLICY = "a:has-text('查看全部')"

    # ==================== 页脚 ====================
    FOOTER_SERVICE_PHONE = "text=400-115-0629"
    FOOTER_ICP = "text=津ICP备"
    FOOTER_COPYRIGHT = "text=工人乐"
    FOOTER_NAV = "footer span.cursor-pointer"

    # ==================== 悬浮功能区 ====================
    FLOAT_CUSTOMER_SERVICE = ".floating-action-label:has-text('在线客服')"
    FLOAT_INTENT_FORM = ".floating-action-label:has-text('意向填报')"

    # ==================== 首页改版新增元素 ====================
    # 全部服务面板
    ALL_SERVICES_PANEL = ".all-services-panel, [class*='all-service'], div:has-text('全部服务')"
    ALL_SERVICES_CATEGORIES = "text=产业链供需对接, text=智能建造, text=公共信息服务, text=建筑金融服务, text=产业政策"
    ALL_SERVICES_SUB_CATEGORIES = "text=建筑建材, text=机械设备, text=劳务用工, text=AI数字工具集, text=示范企业, text=优质项目, text=企业信息查询, text=造价信息, text=产业协会, text=支付担保, text=供应链金融, text=意外伤害保险, text=政策资讯, text=行业动态, text=政策解读, text=会展活动"

    # Banner 区域
    BANNER_CONTAINER = ".banner-container, [class*='banner'], .n-carousel"
    BANNER_BUTTONS = "button:has-text('进入供需对接'), button:has-text('体验AI工具集')"

    # 四大快捷入口
    QUICK_ENTRY_PUBLISH_DEMAND = "text=快速发布需求"
    QUICK_ENTRY_PUBLISH_SUPPLY = "text=发布供给商品"
    QUICK_ENTRY_PURCHASE_INQUIRY = "text=求购询价"
    QUICK_ENTRY_INTELLIGENT_CONSTRUCTION = "text=智能建造申报"
    PURCHASE_INQUIRY_MODAL = "text=立即发布采购需求"
    PURCHASE_INQUIRY_FIELDS = {
        "product_name": "input[placeholder*='采购商品'], input[placeholder*='商品名称']",
        "name": "input[placeholder*='姓名']",
        "phone": "input[placeholder*='电话'], input[placeholder*='手机']",
        "company": "input[placeholder*='公司'], input[placeholder*='个体户']",
    }
    PURCHASE_INQUIRY_SUBMIT = "button:has-text('求购询价')"

    # 右侧登录栏
    RIGHT_LOGIN_BAR = "[class*='login-bar'], .right-login, div:has-text('欢迎来到天津建筑产业平台')"
    RIGHT_LOGIN_BUTTON = "button:has-text('立即登录')"
    RIGHT_LOGIN_AVATAR = "img[src*='logo'], img[src*='avatar'], .avatar-img"

    # 产业链供需对接模块
    SECTION_INDUSTRY_CHAIN = "h2:has-text('产业链供需对接')"
    INDUSTRY_CHAIN_STATS = "text=商品SKU总数, text=累计成交订单, text=平台供应商, text=完成采购需求"
    INDUSTRY_CHAIN_CATEGORIES = {
        "建筑建材": "text=建筑建材",
        "建筑钢材": "text=建筑钢材",
        "水泥混凝土": "text=水泥混凝土",
        "装饰装修材料": "text=装饰装修材料",
        "机械设备": "text=机械设备",
        "塔式起重机": "text=塔式起重机",
        "智能设备": "text=智能设备",
        "土方机械": "text=土方机械",
        "劳务用工": "text=劳务用工",
        "工程管理": "text=工程管理",
        "人机协同班组": "text=人机协同班组",
        "产业需求": "text=产业需求",
        "建筑建材需求": "text=建筑建材需求",
        "机械设备需求": "text=机械设备需求",
        "劳务用工需求": "text=劳务用工需求",
    }
    VIEW_ALL_SUPPLY_HALL = "a:has-text('进入供应大厅')"
    SELECTED_BRANDS = {
        "土建": "text=土建",
        "装饰装修": "text=装饰装修",
        "智能设备": "text=智能设备",
        "专业设备": "text=专业设备",
        "起重机械": "text=起重机械",
    }

    # 智能建造模块
    SECTION_INTELLIGENT_CONSTRUCTION = "h2:has-text('智能建造')"
    IC_STATS = "text=在库优质项目, text=累计应用场景, text=平台AI智能体, text=服务工程项目"
    IC_AI_TOOLS = {
        "AI数字工具集": "text=AI数字工具集",
        "建筑学长AI": "text=建筑学长AI",
        "天工智审": "text=天工智审",
        "TransBIM": "text=TransBIM",
    }
    IC_MERCHANT_ENTERPRISES = {
        "中铁十八局集团": "text=中铁十八局集团",
        "中建科技集团": "text=中建科技集团",
        "中建西部建设": "text=中建西部建设",
    }
    IC_PROJECT_TYPES = {
        "房建项目": "text=房建项目",
        "市政项目": "text=市政项目",
        "其他项目": "text=其他项目",
    }
    IC_TECHNOLOGY_PRODUCTS = {
        "标准与新技术": "text=标准与新技术",
        "智能建造标准": "text=智能建造标准",
        "新技术新产品": "text=新技术新产品",
        "场景申报入口": "text=场景申报入口",
    }
    IC_VIEW_ALL = "a:has-text('进入智能建造')"

    # 公共信息服务模块
    SECTION_PUBLIC_INFO = "h2:has-text('公共信息服务')"
    PUBLIC_INFO_ENTRIES = {
        "企业信息查询": "text=企业信息查询",
        "造价信息": "text=造价信息",
        "产业协会": "text=产业协会",
        "政策法规": "text=政策法规",
        "投标信息推荐": "text=投标信息推荐",
    }
    TENDER_BID_MORE = "a:has-text('更多'), button:has-text('更多')"
    TENDER_WIN_MORE = "a:has-text('更多'), button:has-text('更多')"

    # 建筑金融服务模块
    SECTION_CONSTRUCTION_FINANCE = "h2:has-text('建筑金融服务')"
    FINANCE_PRODUCTS = {
        "支付担保": {"button": "button:has-text('立即体验')", "url": "paymentGuarantee"},
        "履约担保": {"button": "button:has-text('查看详情')", "url": "finance/detail/performance"},
        "农民工工资支付担保": {"button": "button:has-text('查看详情')", "url": "finance/detail/wage-guarantee"},
        "项目融资": {"button": "button:has-text('查看详情')", "url": ""},
        "票据融资": {"button": "button:has-text('立即体验')", "url": ""},
        "订单融资": {"button": "button:has-text('查看详情')", "url": ""},
        "建筑工人意外险": {"button": "button:has-text('查看详情')", "url": ""},
        "雇主责任险": {"button": "button:has-text('查看详情')", "url": ""},
    }
    FINANCE_VIEW_ALL = "a:has-text('进入金融专区')"

    # 产业政策模块
    SECTION_INDUSTRY_POLICY_MODULE = "h2:has-text('产业政策')"
    POLICY_TABS = {
        "政策资讯": "button:has-text('政策资讯')",
        "行业动态": "button:has-text('行业动态')",
        "政策解读": "button:has-text('政策解读')",
        "会展活动": "button:has-text('会展活动')",
    }
    POLICY_MORE_BUTTONS = {
        "更多政策": "a:has-text('更多政策'), button:has-text('更多政策')",
        "更多活动": "a:has-text('更多活动'), button:has-text('更多活动')",
    }
    POLICY_NEWS_ITEMS = "h3:has-text('政策'), h3:has-text('动态'), h3:has-text('解读'), h3:has-text('活动')"

    # 页脚
    FOOTER_SLOGAN = "text=赋能数字产业链，驱动数字化转型新未来"
    FOOTER_QR_CODE = "img[src*='qrcode'], img[src*='QR'], .footer-qrcode"

    # 悬浮入口
    FLOAT_PURCHASE_INQUIRY = ".floating-action-label:has-text('求购询价')"
    FLOAT_PUBLISH_SUPPLY = ".floating-action-label:has-text('发布商品')"
    FLOAT_PHONE = ".floating-action-label:has-text('400'), .phone-icon"

    # ==================== 页面操作 ====================

    def open(self) -> HomePage:
        """打开首页并等待加载"""
        self.goto()
        self.wait_for_load()
        return self

    def click_logo(self) -> None:
        """点击 Logo 返回首页"""
        self.safe_click(self.LOGO)

    # ==================== 导航操作 ====================

    def click_login(self) -> None:
        """点击登录按钮"""
        self.click(self.LOGIN_BTN)

    def click_register(self) -> None:
        """点击注册按钮"""
        self.click(self.REGISTER_BTN)

    def _visible_locator(self, selector: str):
        """返回可见元素优先的定位器（兼容 Web/H5 隐藏重复节点）"""
        return self.visible_locator(selector)

    def fill_search_input(self, text: str) -> None:
        """填充搜索框（自动选择可见输入框，兼容 Web/H5）"""
        search = self._visible_locator(self.SEARCH_INPUT)
        if search.is_visible(timeout=1500):
            try:
                search.fill(text)
            except Exception:
                search.evaluate("(e,v)=>{e.value=v; e.dispatchEvent(new Event('input',{bubbles:true}));}", text)

    def click_search_btn(self) -> None:
        """点击搜索按钮（兼容 Web/H5；无按钮时回车提交）"""
        btn = self._visible_locator(self.SEARCH_BTN)
        if btn.is_visible(timeout=1500):
            btn.click()
        else:
            search = self._visible_locator(self.SEARCH_INPUT)
            if search.is_visible(timeout=1000):
                search.press("Enter")
        self.wait_for_load()

    def do_search(self, keyword: str) -> None:
        """输入关键词并执行搜索"""
        # 结果页输入框/行为可能不同，先确保在首页再执行，避免 serial 共享页状态污染
        try:
            if "searchResult" not in self.page.url and self._visible_locator(self.SEARCH_INPUT).is_visible(timeout=800) is False:
                self.goto()
                self.wait_for_load()
        except Exception:
            try:
                self.goto()
                self.wait_for_load()
            except Exception:
                pass
        self.fill_search_input(keyword)
        try:
            self._visible_locator(self.SEARCH_INPUT).wait_for(state="visible", timeout=1500)
        except Exception:
            pass
        prev_url = self.page.url
        self.click_search_btn()
        try:
            self.page.wait_for_url(lambda u: "searchResult" in u or u != prev_url, timeout=8000)
        except Exception:
            pass
        try:
            self.page.wait_for_load_state("networkidle", timeout=5000)
        except Exception:
            try:
                self.page.wait_for_load_state("domcontentloaded", timeout=3000)
            except Exception:
                pass

    def get_search_result_titles(self, timeout_ms: int = 8000) -> list[str]:
        """获取搜索结果页的商品标题"""
        try:
            self.page.locator("article").first.wait_for(state="attached", timeout=min(timeout_ms, 5000))
        except Exception:
            pass
        cards = self.page.locator("article")
        titles = []
        for i in range(cards.count()):
            try:
                text = (cards.nth(i).text_content(timeout=2000) or "").strip()
            except Exception:
                continue
            if text:
                titles.append(text.replace("\n", " ")[:60])
        return titles

    def has_search_empty_hint(self, timeout_ms: int = 8000) -> bool:
        """搜索结果页是否展示空状态提示（兼容常见文案变体）。"""
        hints = [
            "没有找到相关数据",
            "暂无相关数据",
            "暂无数据",
            "未找到相关",
            "没有找到",
            "搜索结果为空",
        ]
        # 先等待页面出现结果或空状态的常见信号，避免异步渲染竞态
        try:
            self.page.wait_for_function(
                """(hs) => {
                    const t = (document.body && document.body.innerText) || '';
                    if (hs.some(h => t.includes(h))) return true;
                    if (document.querySelector('article')) return true;
                    if (t.includes('共') && t.includes('条')) return true;
                    return false;
                }""",
                arg=hints,
                timeout=min(timeout_ms, 5000),
            )
        except Exception:
            pass
        try:
            body = self.page.locator("body").inner_text(timeout=3000) or ""
        except Exception:
            body = ""
        if any(h in body for h in hints):
            return True
        # 兜底：常见空状态容器
        for sel in [
            ".ant-empty-description",
            ".ant-empty",
            ".n-empty",
            ".el-empty__description",
            "[class*='empty']",
        ]:
            try:
                loc = self.page.locator(sel)
                if self.first_visible(selector, timeout=500) is not None:
                    t = (loc.first.inner_text(timeout=1000) or "").strip()
                    if t and any(x in t for x in ["没有", "暂无", "未找到", "空"]):
                        return True
            except Exception:
                continue
        return False

    def get_search_keyword(self) -> str:
        """从搜索结果页 URL 中解析关键词"""
        from urllib.parse import parse_qs, urlparse
        query = parse_qs(urlparse(self.page.url).query)
        values = query.get("keyword") or []
        return values[0] if values else ""

    # ==================== 热门搜索 ====================

    def get_hot_search_count(self) -> int:
        """获取热搜词按钮数量"""
        if self.is_mobile():
            return self.page.locator(self.HOT_SEARCH_BTNS_MOBILE).count()
        return self.page.locator(self.HOT_SEARCH_BTNS).count()

    def click_hot_search(self, index: int = 0) -> None:
        """点击热搜词按钮"""
        if self.is_mobile():
            btns = self.page.locator(self.HOT_SEARCH_BTNS_MOBILE)
        else:
            btns = self.page.locator(self.HOT_SEARCH_BTNS)
        if btns.count() > index:
            btns.nth(index).click()
            self.wait_for_load()

    # ==================== 轮播图 ====================

    def assert_carousel_loaded(self) -> bool:
        """断言轮播图加载完成"""
        return self.is_visible(self.CAROUSEL_CONTAINER, timeout=5000)

    def get_carousel_dots_count(self) -> int:
        """获取轮播图 dots 数量"""
        return self.page.locator(self.CAROUSEL_DOT).count()

    def get_active_carousel_dot_index(self) -> int:
        """获取当前激活的 dot 索引"""
        dots = self.page.locator(self.CAROUSEL_DOT)
        for i in range(dots.count()):
            dot = dots.nth(i)
            if dot.evaluate("el => el.classList.contains('banner-dot--active') || el.classList.contains('n-carousel__dot--active') || el.getAttribute('aria-current') === 'true'"):
                return i
        return -1

    def click_carousel_dot(self, index: int) -> None:
        """点击指定索引的轮播图 dot"""
        dots = self.page.locator(self.CAROUSEL_DOT)
        if dots.count() > index:
            dots.nth(index).click()
            try:
                self.page.wait_for_function(
                    "(i) => { const d = document.querySelectorAll('.banner-dots button, .n-carousel__dot'); return d[i] && (d[i].classList.contains('banner-dot--active') || d[i].classList.contains('n-carousel__dot--active') || d[i].getAttribute('aria-current')==='true'); }",
                    arg=index,
                    timeout=3000,
                )
            except Exception:
                try:
                    self.page.wait_for_load_state("domcontentloaded", timeout=1500)
                except Exception:
                    pass

    def get_carousel_images_count(self) -> int:
        """获取轮播图图片数量"""
        return self.page.locator(self.CAROUSEL_IMG).count()

    # ==================== 服务链接区 ====================

    def get_service_stats_count(self) -> int:
        """获取统计数字数量"""
        if self.is_mobile():
            return self.page.locator(self.SERVICE_STATS_MOBILE).count()
        return self.page.locator(self.SERVICE_STATS).count()

    def get_service_stats_texts(self) -> list[str]:
        """获取统计数字文本（标签+数值）"""
        texts = []
        # 获取标签
        stats = self.page.locator(self.SERVICE_STATS)
        for i in range(stats.count()):
            text = stats.nth(i).text_content()
            if text and text.strip():
                texts.append(text.strip())
        # 获取数值
        nums = self.page.locator(self.SERVICE_STATS_NUMBERS)
        for i in range(nums.count()):
            text = nums.nth(i).text_content()
            if text and text.strip():
                texts.append(text.strip())
        return texts

    # ==================== 产业服务 ====================

    def scroll_to_industry_service(self) -> None:
        """滚动到产业服务区域"""
        self.scroll_to(self.SECTION_INDUSTRY_SERVICE)

    def get_service_card_titles(self) -> list[str]:
        """获取服务子分类卡片标题"""
        if self.is_mobile():
            cards = self.page.locator(self.SERVICE_CARDS_MOBILE)
        else:
            cards = self.page.locator(self.SERVICE_CARDS)
        titles = []
        for i in range(cards.count()):
            text = cards.nth(i).text_content()
            if text and text.strip():
                titles.append(text.strip())
        return titles

    def click_detail_btn(self, index: int = 0) -> None:
        """点击'了解详情'按钮"""
        btns = self.page.locator(self.DETAIL_BTNS)
        if btns.count() > index:
            btns.nth(index).click()
            self.wait_for_load()

    # ==================== 津筑云商 ====================

    def scroll_to_tjdigital(self) -> None:
        """滚动到津筑云商区域"""
        self.scroll_to(self.SECTION_TJDIGITAL)

    def get_merchant_tab_count(self) -> int:
        """获取生态标签数量"""
        if self.is_mobile():
            # 移动端可能不展示津筑云商区域
            return 0
        return self.page.locator(self.MERCHANT_TAB_ECOLOGY).count() + \
               self.page.locator("button:has-text('建筑服务业')").count() + \
               self.page.locator("button:has-text('建筑制造业')").count() + \
               self.page.locator("button:has-text('建筑建造业')").count()

    def click_merchant_tab(self, tab_text: str) -> None:
        """点击生态标签"""
        if self.is_mobile():
            btn = self.page.locator(f"button:has-text('{tab_text}')").first
            if btn.is_visible():
                btn.click()
                try:
                    self.page.wait_for_load_state("networkidle", timeout=3000)
                except Exception:
                    try:
                        self.page.wait_for_load_state("domcontentloaded", timeout=1500)
                    except Exception:
                        pass
            return
        self.click(f"text={tab_text}")
        try:
            self.page.wait_for_load_state("networkidle", timeout=3000)
        except Exception:
            try:
                self.page.wait_for_load_state("domcontentloaded", timeout=1500)
            except Exception:
                pass

    def get_merchant_images_count(self) -> int:
        """获取企业图片数量"""
        if self.is_mobile():
            return 0
        return self.page.locator(self.MERCHANT_IMAGES).count()

    # ==================== 会展活动 ====================

    def scroll_to_exhibition(self) -> None:
        """滚动到会展活动区域"""
        self.scroll_to(self.SECTION_EXHIBITION)

    def get_activity_card_count(self) -> int:
        """获取活动卡片数量"""
        if self.is_mobile():
            return self.page.locator(self.ACTIVITY_CARDS_MOBILE).count()
        return self.page.locator(self.ACTIVITY_CARDS).count()

    def get_activity_card_titles(self) -> list[str]:
        """获取活动卡片标题"""
        if self.is_mobile():
            cards = self.page.locator(self.ACTIVITY_CARDS_MOBILE)
        else:
            cards = self.page.locator(self.ACTIVITY_CARDS)
        titles = []
        for i in range(cards.count()):
            text = cards.nth(i).text_content()
            if text and text.strip():
                titles.append(text.strip())
        return titles

    # ==================== 产业需求 ====================

    def scroll_to_demand(self) -> None:
        """滚动到产业需求区域"""
        self.scroll_to(self.SECTION_DEMAND)

    def get_demand_item_count(self) -> int:
        """获取需求条目数量"""
        if self.is_mobile():
            return self.page.locator(self.DEMAND_ITEMS_MOBILE).count()
        return self.page.locator(self.DEMAND_ITEMS).count()

    def get_demand_item_titles(self) -> list[str]:
        """获取需求条目标题"""
        if self.is_mobile():
            items = self.page.locator(self.DEMAND_ITEMS_MOBILE)
        else:
            items = self.page.locator(self.DEMAND_ITEMS)
        titles = []
        for i in range(min(items.count(), 20)):
            text = items.nth(i).text_content()
            if text and text.strip():
                titles.append(text.strip())
        return titles

    def click_view_all_demand(self) -> None:
        """点击产业需求'查看全部'（按 href 精确定位，避免点到会展的查看全部）"""
        btns = self.page.locator(self.VIEW_ALL_DEMAND)
        for i in range(btns.count()):
            btn = btns.nth(i)
            href = btn.get_attribute("href") or ""
            if "demandPage" in href:
                old_url = self.page.url
                btn.click()
                self.wait_for_load()
                self.wait_for_url_change(old_url)
                return
        # 兜底：点击最后一个查看全部（产业需求区块）
        fallback = self.page.locator("a:has-text('查看全部')").last
        if fallback.is_visible():
            old_url = self.page.url
            fallback.click()
            self.wait_for_load()
            self.wait_for_url_change(old_url)

    def click_view_all_exhibition(self) -> None:
        """点击会展活动'查看全部'（按 href 精确定位）"""
        btns = self.page.locator("a:has-text('查看全部')")
        for i in range(btns.count()):
            btn = btns.nth(i)
            href = btn.get_attribute("href") or ""
            if "exhibitionActivity" in href:
                old_url = self.page.url
                btn.click()
                self.wait_for_load()
                self.wait_for_url_change(old_url)
                return
        fallback = self.page.locator(self.SECTION_EXHIBITION).locator("xpath=following::a[normalize-space()='查看全部'][1]").first
        if fallback.is_visible(timeout=2000):
            old_url = self.page.url
            fallback.click()
            self.wait_for_load()
            self.wait_for_url_change(old_url)

    # ==================== 产业政策 ====================

    def scroll_to_policy(self) -> None:
        """滚动到产业政策区域"""
        self.scroll_to(self.SECTION_POLICY)

    def get_policy_tab_count(self) -> int:
        """获取政策标签页数量"""
        return self.page.locator("button:has-text('行业动态'), button:has-text('政策资讯'), button:has-text('政策解读')").count()

    def click_policy_tab(self, tab_text: str) -> None:
        """点击产业政策 Tab"""
        self.click(f"text={tab_text}")
        try:
            self.page.wait_for_load_state("networkidle", timeout=3000)
        except Exception:
            try:
                self.page.wait_for_load_state("domcontentloaded", timeout=1500)
            except Exception:
                pass

    def get_news_item_count(self) -> int:
        """获取新闻条目数量"""
        if self.is_mobile():
            return self.page.locator(self.NEWS_ITEMS_MOBILE).count()
        return self.page.locator(self.NEWS_ITEMS).count()

    def get_news_item_titles(self) -> list[str]:
        """获取新闻条目标题"""
        if self.is_mobile():
            items = self.page.locator(self.NEWS_ITEMS_MOBILE)
        else:
            items = self.page.locator(self.NEWS_ITEMS)
        titles = []
        for i in range(min(items.count(), 10)):
            text = items.nth(i).text_content()
            if text and text.strip():
                titles.append(text.strip())
        return titles

    def click_view_all_policy(self) -> None:
        """点击产业政策'查看全部'"""
        btns = self.page.locator(self.VIEW_ALL_POLICY)
        for i in range(btns.count()):
            btn = btns.nth(i)
            href = btn.get_attribute("href") or ""
            if "industryNews" in href:
                old_url = self.page.url
                btn.click()
                self.wait_for_load()
                self.wait_for_url_change(old_url)
                return

    # ==================== 页脚 ====================

    def scroll_to_footer(self) -> None:
        """滚动到页脚"""
        self.page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        try:
            self.page.wait_for_load_state("domcontentloaded", timeout=3000)
        except Exception:
            pass

    def click_footer_phone(self) -> None:
        """点击页脚服务电话"""
        phone = self.page.locator(self.FOOTER_SERVICE_PHONE).first
        if phone.is_visible():
            phone.click()

    def get_footer_nav_count(self) -> int:
        """获取页脚导航链接数量"""
        return self.page.locator("footer span.cursor-pointer").count()

    # ==================== 悬浮按钮 ====================

    def click_customer_service(self) -> None:
        """点击在线客服"""
        btn = self.page.locator(self.FLOAT_CUSTOMER_SERVICE).first
        if btn.is_visible():
            btn.click()
            try:
                self.page.wait_for_load_state("networkidle", timeout=3000)
            except Exception:
                try:
                    self.page.wait_for_load_state("domcontentloaded", timeout=1500)
                except Exception:
                    pass

    def click_intent_form(self) -> None:
        """点击意向填报"""
        btn = self.page.locator(self.FLOAT_INTENT_FORM).first
        if btn.is_visible():
            btn.click()
            try:
                self.page.wait_for_load_state("networkidle", timeout=3000)
            except Exception:
                try:
                    self.page.wait_for_load_state("domcontentloaded", timeout=1500)
                except Exception:
                    pass

    # ==================== 首页改版新增操作 ====================

    # 全部服务面板
    def open_all_services_panel(self) -> None:
        """打开全部服务面板（悬浮或点击触发）"""
        panel = self.page.locator(self.ALL_SERVICES_PANEL).first
        if panel.is_visible():
            return
        # 尝试悬浮触发
        trigger = self.page.locator("text=全部服务").first
        if trigger.is_visible():
            trigger.hover()
            try:
                self.page.wait_for_timeout(500)
            except Exception:
                pass
        # 如果悬浮不工作，尝试点击
        panel = self.page.locator(self.ALL_SERVICES_PANEL).first
        if not panel.is_visible() and trigger.is_visible():
            trigger.click()
            try:
                self.page.wait_for_timeout(500)
            except Exception:
                pass

    def ensure_all_services_visible(self) -> None:
        """确保全部服务面板内容可见（某些页面可能不需要打开面板）"""
        # 先确保在首页
        if not self.is_homepage():
            self.goto()
        # 直接检查一级类目是否可见
        for name in ["产业链供需对接", "智能建造", "公共信息服务", "建筑金融服务", "产业政策"]:
            el = self.page.locator(f"text={name}").first
            if not el.is_visible(timeout=500):
                self.open_all_services_panel()
                break

    def is_homepage(self) -> bool:
        """检查是否在首页"""
        try:
            # 检查首页特有元素（如轮播图或全部服务触发器）
            return self.page.locator("text=全部服务").first.is_visible(timeout=1000)
        except Exception:
            return False

    def get_all_services_categories(self) -> list[str]:
        """获取全部服务面板的一级类目"""
        self.ensure_all_services_visible()
        categories = []
        for name, selector in [
            ("产业链供需对接", "text=产业链供需对接"),
            ("智能建造", "text=智能建造"),
            ("公共信息服务", "text=公共信息服务"),
            ("建筑金融服务", "text=建筑金融服务"),
            ("产业政策", "text=产业政策"),
        ]:
            el = self.page.locator(selector).first
            if el.is_visible(timeout=1000):
                categories.append(name)
        return categories

    def get_all_services_sub_categories(self, category_name: str) -> list[str]:
        """获取指定一级类目下的二级标签"""
        self.ensure_all_services_visible()
        # 悬浮该类目
        cat_el = self.page.locator(f"text={category_name}").first
        if cat_el.is_visible(timeout=1000):
            cat_el.hover()
            try:
                self.page.wait_for_timeout(500)
            except Exception:
                pass
        subs = []
        sub_map = {
            "产业链供需对接": ["建筑建材", "机械设备", "劳务用工"],
            "智能建造": ["AI数字工具集", "示范企业", "优质项目"],
            "公共信息服务": ["企业信息查询", "造价信息", "产业协会"],
            "建筑金融服务": ["支付担保", "供应链金融", "意外伤害保险"],
            "产业政策": ["政策资讯", "行业动态", "政策解读", "会展活动"],
        }
        for sub in sub_map.get(category_name, []):
            el = self.page.locator(f"text={sub}").first
            if el.is_visible(timeout=1000):
                subs.append(sub)
        return subs

    def click_all_services_sub_category(self, sub_name: str) -> None:
        """点击全部服务面板中的二级标签（或一级类目）"""
        self.ensure_all_services_visible()
        # 先悬浮父类目（如果是二级标签）
        parent = self._get_sub_category_parent(sub_name)
        if parent:
            parent_el = self.page.locator(f"button.service-title:has-text('{parent}')").first
            if parent_el.is_visible(timeout=1000):
                # 使用 JavaScript 悬浮避免被 floor-nav 拦截
                parent_el.evaluate("el => { el.dispatchEvent(new MouseEvent('mouseenter', {bubbles: true})); el.dispatchEvent(new MouseEvent('mouseover', {bubbles: true})); el.setAttribute('aria-expanded', 'true'); }")
                try:
                    self.page.wait_for_timeout(500)
                except Exception:
                    pass
            el = self.page.locator(f"button.service-child:has-text('{sub_name}')").first
        else:
            # 一级类目
            el = self.page.locator(f"button.service-title:has-text('{sub_name}')").first
        if el.is_visible(timeout=2000):
            # 使用 JavaScript 点击避免被 floor-nav 拦截
            el.evaluate("el => el.click()")
            self.wait_for_load()

    def click_all_services_sub_category_new_tab(self, sub_name: str):
        """点击全部服务面板中的二级标签（会打开新标签页），返回新页面"""
        self.ensure_all_services_visible()
        # 先悬浮父类目
        parent = self._get_sub_category_parent(sub_name)
        if parent:
            parent_el = self.page.locator(f"button.service-title:has-text('{parent}')").first
            if parent_el.is_visible(timeout=1000):
                # 使用 JavaScript 悬浮避免被 floor-nav 拦截
                parent_el.evaluate("el => { el.dispatchEvent(new MouseEvent('mouseenter', {bubbles: true})); el.dispatchEvent(new MouseEvent('mouseover', {bubbles: true})); el.setAttribute('aria-expanded', 'true'); }")
                try:
                    self.page.wait_for_timeout(500)
                except Exception:
                    pass
        el = self.page.locator(f"button.service-child:has-text('{sub_name}')").first
        if el.is_visible(timeout=2000):
            with self.page.context.expect_page() as new_page_info:
                el.click()
            new_page = new_page_info.value
            new_page.wait_for_load_state("domcontentloaded", timeout=5000)
            return new_page
        return None

    def _get_sub_category_parent(self, sub_name: str) -> str | None:
        """获取二级标签对应的一级类目"""
        mapping = {
            "建筑建材": "产业链供需对接",
            "机械设备": "产业链供需对接",
            "劳务用工": "产业链供需对接",
            "产业需求": "产业链供需对接",
            "AI数字工具集": "智能建造",
            "示范企业": "智能建造",
            "优质项目": "智能建造",
            "企业信息查询": "公共信息服务",
            "造价信息": "公共信息服务",
            "产业协会": "公共信息服务",
            "支付担保": "建筑金融服务",
            "供应链金融": "建筑金融服务",
            "意外伤害保险": "建筑金融服务",
            "政策资讯": "产业政策",
            "行业动态": "产业政策",
            "政策解读": "产业政策",
            "会展活动": "产业政策",
        }
        return mapping.get(sub_name)

    # Banner 区域
    def get_banner_buttons(self) -> list[str]:
        """获取 Banner 上的按钮文案"""
        buttons = []
        btns = self.page.locator(self.BANNER_BUTTONS)
        for i in range(btns.count()):
            text = btns.nth(i).text_content()
            if text and text.strip():
                buttons.append(text.strip())
        return buttons

    def click_banner_button(self, button_text: str) -> None:
        """点击 Banner 按钮"""
        btn = self.page.locator(f"button:has-text('{button_text}')").first
        if btn.is_visible(timeout=2000):
            btn.click()
            self.wait_for_load()

    # 四大快捷入口
    def get_quick_entry_texts(self) -> list[str]:
        """获取四大快捷入口文案"""
        entries = []
        for selector in [
            self.QUICK_ENTRY_PUBLISH_DEMAND,
            self.QUICK_ENTRY_PUBLISH_SUPPLY,
            self.QUICK_ENTRY_PURCHASE_INQUIRY,
            self.QUICK_ENTRY_INTELLIGENT_CONSTRUCTION,
        ]:
            el = self.page.locator(selector).first
            if el.is_visible(timeout=1000):
                text = el.text_content()
                if text and text.strip():
                    entries.append(text.strip())
        return entries

    def click_quick_entry(self, entry_name: str) -> None:
        """点击快捷入口"""
        selector_map = {
            "快速发布需求": self.QUICK_ENTRY_PUBLISH_DEMAND,
            "发布供给商品": self.QUICK_ENTRY_PUBLISH_SUPPLY,
            "求购询价": self.QUICK_ENTRY_PURCHASE_INQUIRY,
            "智能建造申报": self.QUICK_ENTRY_INTELLIGENT_CONSTRUCTION,
        }
        selector = selector_map.get(entry_name)
        if selector:
            el = self.page.locator(selector).first
            if el.is_visible(timeout=2000):
                el.click()
                self.wait_for_load()

    def is_purchase_inquiry_modal_open(self) -> bool:
        """检查求购询价弹窗是否打开"""
        return self.page.locator(self.PURCHASE_INQUIRY_MODAL).is_visible(timeout=2000)

    def fill_purchase_inquiry(self, product_name: str, name: str, phone: str, company: str) -> None:
        """填写求购询价弹窗"""
        fields = self.PURCHASE_INQUIRY_FIELDS
        for field_name, value in [
            ("product_name", product_name),
            ("name", name),
            ("phone", phone),
            ("company", company),
        ]:
            selector = fields.get(field_name)
            if selector:
                inp = self.page.locator(selector).first
                if inp.is_visible(timeout=1000):
                    inp.fill(value)

    def submit_purchase_inquiry(self) -> None:
        """提交求购询价"""
        btn = self.page.locator(self.PURCHASE_INQUIRY_SUBMIT).first
        if btn.is_visible(timeout=1000):
            btn.click()

    def close_purchase_inquiry_modal(self, method: str = "close_btn") -> None:
        """关闭求购询价弹窗"""
        modal = self.page.locator(self.PURCHASE_INQUIRY_MODAL)
        if method == "close_btn":
            close_btn = modal.locator("button:has-text('×'), button:has-text('关闭'), .close").first
            if close_btn.is_visible():
                close_btn.click()
        elif method == "overlay":
            # 点击遮罩区域
            overlay = self.page.locator(".modal-mask, .ant-modal-mask, [class*='mask']").first
            if overlay.is_visible():
                overlay.click()
        elif method == "escape":
            self.page.keyboard.press("Escape")
        try:
            self.page.wait_for_timeout(300)
        except Exception:
            pass

    # 右侧登录栏
    def get_right_login_bar_text(self) -> str:
        """获取右侧登录栏文本"""
        el = self.page.locator(self.RIGHT_LOGIN_BAR).first
        if el.is_visible(timeout=1000):
            return el.text_content() or ""
        return ""

    def click_right_login_button(self) -> None:
        """点击右侧登录栏的登录按钮"""
        btn = self.page.locator(self.RIGHT_LOGIN_BUTTON).first
        if btn.is_visible(timeout=1000):
            btn.click()
            self.wait_for_load()

    # 产业链供需对接模块
    def scroll_to_industry_chain(self) -> None:
        """滚动到产业链供需对接模块"""
        self.scroll_to(self.SECTION_INDUSTRY_CHAIN)

    def get_industry_chain_stats(self) -> list[str]:
        """获取产业链供需对接统计指标"""
        stats = []
        for selector in self.INDUSTRY_CHAIN_STATS:
            el = self.page.locator(selector).first
            if el.is_visible(timeout=1000):
                text = el.text_content()
                if text and text.strip():
                    stats.append(text.strip())
        return stats

    def click_industry_chain_category(self, category_name: str) -> None:
        """点击产业链供需对接分类"""
        selector = self.INDUSTRY_CHAIN_CATEGORIES.get(category_name)
        if selector:
            el = self.page.locator(selector).first
            if el.is_visible(timeout=2000):
                old_url = self.page.url
                el.click()
                self.wait_for_load()
                self.wait_for_url_change(old_url)

    def click_view_all_supply_hall(self) -> None:
        """点击进入供应大厅"""
        el = self.page.locator(self.VIEW_ALL_SUPPLY_HALL).first
        if el.is_visible(timeout=2000):
            old_url = self.page.url
            el.click()
            self.wait_for_load()
            self.wait_for_url_change(old_url)

    def click_selected_brand(self, brand_name: str) -> None:
        """点击精选品牌"""
        selector = self.SELECTED_BRANDS.get(brand_name)
        if selector:
            el = self.page.locator(selector).first
            if el.is_visible(timeout=2000):
                old_url = self.page.url
                el.click()
                self.wait_for_load()
                self.wait_for_url_change(old_url)

    # 智能建造模块
    def scroll_to_intelligent_construction(self) -> None:
        """滚动到智能建造模块"""
        self.scroll_to(self.SECTION_INTELLIGENT_CONSTRUCTION)

    def get_ic_stats(self) -> list[str]:
        """获取智能建造统计指标"""
        stats = []
        for selector in self.IC_STATS:
            el = self.page.locator(selector).first
            if el.is_visible(timeout=1000):
                text = el.text_content()
                if text and text.strip():
                    stats.append(text.strip())
        return stats

    def click_ic_ai_tool(self, tool_name: str) -> None:
        """点击 AI 数字工具集子入口"""
        selector = self.IC_AI_TOOLS.get(tool_name)
        if selector:
            el = self.page.locator(selector).first
            if el.is_visible(timeout=2000):
                old_url = self.page.url
                el.click()
                self.wait_for_load()
                self.wait_for_url_change(old_url)

    def click_ic_merchant(self, enterprise_name: str) -> None:
        """点击示范企业"""
        selector = self.IC_MERCHANT_ENTERPRISES.get(enterprise_name)
        if selector:
            el = self.page.locator(selector).first
            if el.is_visible(timeout=2000):
                old_url = self.page.url
                el.click()
                self.wait_for_load()
                self.wait_for_url_change(old_url)

    def click_ic_project_type(self, project_type: str) -> None:
        """点击优质项目类型"""
        selector = self.IC_PROJECT_TYPES.get(project_type)
        if selector:
            el = self.page.locator(selector).first
            if el.is_visible(timeout=2000):
                old_url = self.page.url
                el.click()
                self.wait_for_load()
                self.wait_for_url_change(old_url)

    def click_ic_technology(self, tech_name: str) -> None:
        """点击标准与新技术入口"""
        selector = self.IC_TECHNOLOGY_PRODUCTS.get(tech_name)
        if selector:
            el = self.page.locator(selector).first
            if el.is_visible(timeout=2000):
                old_url = self.page.url
                el.click()
                self.wait_for_load()
                self.wait_for_url_change(old_url)

    def click_ic_view_all(self) -> None:
        """点击进入智能建造"""
        el = self.page.locator(self.IC_VIEW_ALL).first
        if el.is_visible(timeout=2000):
            old_url = self.page.url
            el.click()
            self.wait_for_load()
            self.wait_for_url_change(old_url)

    # 公共信息服务模块
    def scroll_to_public_info(self) -> None:
        """滚动到公共信息服务模块"""
        self.scroll_to(self.SECTION_PUBLIC_INFO)

    def click_public_info_entry(self, entry_name: str) -> None:
        """点击公共信息服务入口"""
        selector = self.PUBLIC_INFO_ENTRIES.get(entry_name)
        if selector:
            el = self.page.locator(selector).first
            if el.is_visible(timeout=2000):
                old_url = self.page.url
                el.click()
                self.wait_for_load()
                self.wait_for_url_change(old_url)

    def click_tender_more(self, index: int = 0) -> None:
        """点击招标/中标更多"""
        btns = self.page.locator(self.TENDER_BID_MORE)
        if btns.count() > index:
            btns.nth(index).click()
            self.wait_for_load()

    # 建筑金融服务模块
    def scroll_to_construction_finance(self) -> None:
        """滚动到建筑金融服务模块"""
        self.scroll_to(self.SECTION_CONSTRUCTION_FINANCE)

    def get_finance_product_names(self) -> list[str]:
        """获取金融产品名称"""
        names = []
        for name in self.FINANCE_PRODUCTS:
            el = self.page.locator(f"text={name}").first
            if el.is_visible(timeout=1000):
                names.append(name)
        return names

    def click_finance_product_button(self, product_name: str) -> None:
        """点击金融产品按钮"""
        product = self.FINANCE_PRODUCTS.get(product_name)
        if product:
            btn_selector = product["button"]
            el = self.page.locator(btn_selector).first
            if el.is_visible(timeout=2000):
                old_url = self.page.url
                el.click()
                self.wait_for_load()
                self.wait_for_url_change(old_url)

    def click_finance_view_all(self) -> None:
        """点击进入金融专区"""
        el = self.page.locator(self.FINANCE_VIEW_ALL).first
        if el.is_visible(timeout=2000):
            old_url = self.page.url
            el.click()
            self.wait_for_load()
            self.wait_for_url_change(old_url)

    # 产业政策模块
    def scroll_to_industry_policy_module(self) -> None:
        """滚动到产业政策模块"""
        self.scroll_to(self.SECTION_INDUSTRY_POLICY_MODULE)

    def click_policy_tab(self, tab_name: str) -> None:
        """点击产业政策 Tab"""
        selector = self.POLICY_TABS.get(tab_name)
        if selector:
            el = self.page.locator(selector).first
            if el.is_visible(timeout=2000):
                el.click()
                try:
                    self.page.wait_for_load_state("networkidle", timeout=3000)
                except Exception:
                    try:
                        self.page.wait_for_load_state("domcontentloaded", timeout=1500)
                    except Exception:
                        pass

    def get_policy_more_button_text(self) -> str:
        """获取产业政策更多按钮文案"""
        for text, selector in self.POLICY_MORE_BUTTONS.items():
            el = self.page.locator(selector).first
            if el.is_visible(timeout=1000):
                return text
        return ""

    def click_policy_more(self) -> None:
        """点击产业政策更多按钮"""
        el = self.page.locator(self.POLICY_MORE_BUTTONS["更多政策"]).first
        if not el.is_visible(timeout=1000):
            el = self.page.locator(self.POLICY_MORE_BUTTONS["更多活动"]).first
        if el.is_visible(timeout=1000):
            old_url = self.page.url
            el.click()
            self.wait_for_load()
            self.wait_for_url_change(old_url)

    def get_policy_news_titles(self) -> list[str]:
        """获取产业政策新闻标题"""
        titles = []
        items = self.page.locator(self.POLICY_NEWS_ITEMS)
        for i in range(min(items.count(), 10)):
            text = items.nth(i).text_content()
            if text and text.strip():
                titles.append(text.strip())
        return titles

    # 页脚
    def get_footer_slogan(self) -> str:
        """获取页脚 slogan"""
        el = self.page.locator(self.FOOTER_SLOGAN).first
        if el.is_visible(timeout=1000):
            return el.text_content() or ""
        return ""

    def get_footer_qr_code_count(self) -> int:
        """获取页脚二维码数量"""
        return self.page.locator(self.FOOTER_QR_CODE).count()

    # 悬浮入口
    def click_float_purchase_inquiry(self) -> None:
        """点击悬浮求购询价"""
        btn = self.page.locator(self.FLOAT_PURCHASE_INQUIRY).first
        if btn.is_visible():
            btn.click()

    def click_float_publish_supply(self) -> None:
        """点击悬浮发布商品"""
        btn = self.page.locator(self.FLOAT_PUBLISH_SUPPLY).first
        if btn.is_visible():
            btn.click()

    def click_float_phone(self) -> None:
        """点击悬浮电话"""
        btn = self.page.locator(self.FLOAT_PHONE).first
        if btn.is_visible():
            btn.click()

    # ==================== 断言辅助 ====================

    def assert_page_loaded(self) -> None:
        """断言首页加载完成"""
        title = self.page.title()
        assert "天津市建筑产业互联网平台" in title, f"标题不匹配，实际: {title}"

    def assert_nav_links_exists(self, expected: list[str]) -> None:
        """断言导航包含所有预期链接"""
        nav_texts = self.get_nav_texts()
        missing = [text for text in expected if text not in nav_texts]
        assert not missing, f"导航缺少: {missing}"

    def assert_url_contains(self, fragment: str) -> None:
        """断言 URL 包含指定字符串"""
        url = self.page.url
        assert fragment in url, f"URL 不包含 '{fragment}'，实际 URL: {url}"
