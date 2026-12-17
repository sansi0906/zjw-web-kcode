"""测试数据工厂：给每条用例生成唯一、可追溯、可清理定位的测试数据。

为什么要做：之前多处硬编码「自动化测试钢材 / 张三 / 固定手机号」，
跑多次后后台无法分辨哪条是本次产生、也无法判断数据是否残留。
这里统一加 `run_id + 序号` 后缀，测试数据在后台可按前缀一次性检索清理。

用法：
    def test_x(factory):
        payload = factory.inquiry()
        modal.fill(payload)          # 顺序：品名 / 联系人 / 手机 / 公司
        factory.attach(allure)       # 把本次造的数据贴到报告，便于后台核对
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

DEFAULT_PHONE = "13800000000"
DEFAULT_COMPANY = "自动化测试企业"
DEFAULT_CONTACT = "测试联系人"


def _run_id() -> str:
    return time.strftime("%m%d%H%M")


@dataclass
class DataFactory:
    run_id: str = field(default_factory=_run_id)
    counter: int = 0
    created: list[tuple[str, str]] = field(default_factory=list)

    def text(self, prefix: str = "自动化测试", tag: str = "") -> str:
        """唯一文案：前缀-标签-批次号-序号，便于后台按前缀检索。"""
        self.counter += 1
        parts = [prefix]
        if tag:
            parts.append(tag)
        parts.append(self.run_id)
        parts.append(f"{self.counter:03d}")
        value = "-".join(parts)
        self.created.append(("text", value))
        return value

    def inquiry(
        self,
        product: str = "钢材",
        contact: str = DEFAULT_CONTACT,
        phone: str = DEFAULT_PHONE,
        company: str = DEFAULT_COMPANY,
    ) -> list[str]:
        """首页求购询价弹窗的四个字段值（顺序与 modal.fill 一致）。"""
        name = self.text(f"自动化测试-{product}", "求购")
        self.created.append(("inquiry", name))
        return [name, contact, phone, company]

    def attach(self, allure_module) -> None:
        if not self.created:
            return
        lines = "\n".join(f"{k}: {v}" for k, v in self.created)
        allure_module.attach(
            f"本次运行造数（run_id={self.run_id}，可在后台按前缀检索清理）：\n{lines}",
            name="测试数据",
            attachment_type=allure_module.attachment_type.TEXT,
        )
