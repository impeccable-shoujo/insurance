from rag.text_guard import is_safe_rewrite

RAW = """# 保障责任
住院治疗 30 天以内，赔付 ¥100,000 元，免赔额 1,000 元。
承保险种生效后 90 天为等待期，续保无等待期。
"""


def test_accepts_heading_format_only_changes() -> None:
    rewritten = """## 一、保障责任
住院治疗 30 天以内，赔付 ¥100,000 元，免赔额 1,000 元。
承保险种生效后 90 天为等待期，续保无等待期。
"""

    assert is_safe_rewrite(RAW, rewritten)


def test_rejects_changed_amount() -> None:
    rewritten = RAW.replace("¥100,000", "¥10,000")

    assert not is_safe_rewrite(RAW, rewritten)


def test_rejects_changed_waiting_period() -> None:
    rewritten = RAW.replace("90 天", "30 天")

    assert not is_safe_rewrite(RAW, rewritten)


def test_rejects_large_content_loss() -> None:
    assert not is_safe_rewrite(RAW, "# 保障责任\n住院治疗 30 天以内。")


def test_rejects_empty_output() -> None:
    assert not is_safe_rewrite(RAW, "   ")
