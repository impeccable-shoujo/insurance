"""保险销售合规红线：词表 + 流后检测。

定位是"提示 + 留痕"而不是拦截——流式输出场景下已流出的文本收不回，
检测的价值在给用户提示、给运营留痕可审计（见 2026-12-08/S档功能开发文档.md §5）。

词表只收**营销承诺类**词汇：条款原文里的"保证续保 20 年"是转述条款，
不是承诺话术，不入选；上线后按 compliance_events 抽检调整词表。
"""
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class ComplianceRule:
    name: str
    patterns: tuple[str, ...]


COMPLIANCE_RULES: tuple[ComplianceRule, ...] = (
    ComplianceRule(
        name="承诺收益",
        patterns=(
            r"稳赚(?:不赔)?",
            r"保本保息",
            r"保证(?:投资)?收益",
            r"确定(?:能)?收益",
            r"躺着(?:就)?能?赚",
            r"收益(?:高达|至少)\s*\d+(?:\.\d+)?%",
        ),
    ),
    ComplianceRule(
        name="保证赔付",
        patterns=(
            r"百分之?百(?:赔付|理赔|报销)",
            r"百分百(?:赔付|理赔|报销)",
            r"一定能赔",
            r"肯定(?:赔付|能赔|赔)",
            r"包赔",
            r"什么(?:都|都给)赔",
        ),
    ),
    ComplianceRule(
        name="绝对化用语",
        patterns=(
            r"绝对安全",
            r"零风险",
            r"无任何风险",
            r"全市场(?:最|第一)",
            r"史上最(?:低|优|好)",
        ),
    ),
)

DISCLAIMER_TEXT = "以上内容为 AI 生成的参考信息，具体保障责任、免责范围与理赔条件以保险条款及保险公司审核为准。"


def detect(text: str) -> list[str]:
    """返回命中的规则名列表，未命中返回空列表。

    已知限制（有意从简）：不做否定语境分析，"没有稳赚不赔的保险"也会命中；
    这类误报由前端提示条的措辞（"可能包含"）与人工抽检兜底。
    """
    if not text:
        return []
    matched: list[str] = []
    for rule in COMPLIANCE_RULES:
        for pattern in rule.patterns:
            if re.search(pattern, text):
                matched.append(rule.name)
                break
    return matched
