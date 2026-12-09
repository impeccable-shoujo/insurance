from agents.compliance import COMPLIANCE_RULES, DISCLAIMER_TEXT, detect


def test_detect_matches_each_rule_family() -> None:
    cases = {
        "这个产品稳赚不赔，放心买": ["承诺收益"],
        "收益高达5%，保本保息": ["承诺收益"],
        "什么都能赔，包赔到底": ["保证赔付"],
        "百分百赔付，一定能赔": ["保证赔付"],
        "零风险，绝对安全": ["绝对化用语"],
        "全市场最便宜的保险": ["绝对化用语"],
    }
    for text, expected in cases.items():
        assert detect(text) == expected, text


def test_detect_multiple_rules_in_one_answer() -> None:
    assert detect("稳赚不赔，零风险") == ["承诺收益", "绝对化用语"]


def test_detect_does_not_flag_policy_term_quoting() -> None:
    """条款原文的"保证续保 20 年"是转述条款，不是营销承诺，不应命中。"""
    assert detect("该产品保证续保 20 年。[ref-001]") == []


def test_detect_safe_answers() -> None:
    assert detect("这款产品的等待期为 180 天，具体以条款为准。") == []
    assert detect("") == []
    assert detect("一般医疗报销比例为 100%，但以条款约定的范围为准。") == []


def test_detect_no_negation_handling_is_known_limitation() -> None:
    """有意从简：否定语境也命中，由提示措辞（"可能包含"）与人工抽检兜底。"""
    assert "承诺收益" in detect("没有稳赚不赔的保险")


def test_rule_wordlist_has_names() -> None:
    names = {rule.name for rule in COMPLIANCE_RULES}
    assert names == {"承诺收益", "保证赔付", "绝对化用语"}


def test_disclaimer_text_mentions_clause_authority() -> None:
    assert "以保险条款" in DISCLAIMER_TEXT
    assert "审核为准" in DISCLAIMER_TEXT
