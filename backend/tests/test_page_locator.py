from rag.page_locator import (
    PageLocator,
    _first_page_containing,
    _normalize,
    _probe_text,
    _strip_markdown,
)

PAGE_A = _normalize("信美相互星辰守护B款少儿重疾险条款\n注册号：C00000000000001\n本合同的等待期为180天。")
PAGE_B = _normalize("责任免除\n因下列情形之一导致被保险人发生疾病或接受治疗的，本公司不承担给付保险金的责任。")
PAGE_C = _normalize("附则\n本条款自2026年1月1日起适用。")


def make_locator(page_texts: list[str]) -> PageLocator:
    locator = PageLocator()
    locator._cache["test.pdf"] = [_normalize(text) for text in page_texts]
    return locator


def test_normalize_removes_all_whitespace() -> None:
    assert _normalize("等 待 期\n180 天") == "等待期180天"


def test_strip_markdown_drops_heading_lines_and_bold() -> None:
    content = "# 责任免除\n\n因下列情形之一的，**本公司不承担**给付责任。"
    stripped = _strip_markdown(content)
    assert stripped.startswith("因下列情形之一的")
    assert "**" not in stripped
    assert "责任免除" not in stripped  # 标题行整行丢弃


def test_probe_text_merges_short_sentences() -> None:
    probe = _probe_text(_normalize("等待。180天。规定。"), from_start=True)
    assert len(probe) >= 10
    assert probe.startswith("等待。180天。")


def test_first_page_containing_is_one_based_and_scans_forward() -> None:
    pages = [PAGE_A, PAGE_B, PAGE_C]
    assert _first_page_containing(pages, "等待期为180天") == 1
    assert _first_page_containing(pages, "不承担给付保险金", 1) == 2
    assert _first_page_containing(pages, "不承担给付保险金", 2) == 2
    assert _first_page_containing(pages, "不存在的探针", 1) is None


def test_locate_single_page_match() -> None:
    locator = make_locator([PAGE_A, PAGE_B, PAGE_C])

    result = locator.locate("test.pdf", "本合同的等待期为180天。")

    assert result == (1, 1)


def test_locate_cross_page_content() -> None:
    locator = make_locator([PAGE_A, PAGE_B, PAGE_C])

    content = "本合同的等待期为180天。\n\n因下列情形之一导致被保险人发生疾病或接受治疗的，本公司不承担给付保险金的责任。"
    result = locator.locate("test.pdf", content)

    assert result == (1, 2)


def test_locate_returns_none_when_head_probe_not_found() -> None:
    locator = make_locator([PAGE_A, PAGE_B, PAGE_C])

    assert locator.locate("test.pdf", "条款里完全没有的一句话内容足够长。") is None


def test_locate_returns_none_when_content_empty() -> None:
    locator = make_locator([PAGE_A, PAGE_B, PAGE_C])

    assert locator.locate("test.pdf", "# 只有标题") is None


def test_locate_handles_markdown_heavy_content() -> None:
    """LLM 改写后的 Markdown 内容（含标题与加粗）也能对齐。"""
    locator = make_locator([PAGE_A, PAGE_B, PAGE_C])

    content = "### 责任免除\n\n因下列情形之一导致被保险人发生疾病或接受治疗的，**本公司不承担**给付保险金的责任。"
    result = locator.locate("test.pdf", content)

    assert result == (2, 2)


def test_pages_caches_and_survives_read_errors(monkeypatch) -> None:
    """PDF 缺失/损坏时返回空列表并缓存，不反复读盘。"""
    locator = PageLocator()

    import pypdf

    def explode(path: str):
        raise FileNotFoundError(path)

    monkeypatch.setattr(pypdf, "PdfReader", explode)

    assert locator.pages("missing.pdf") == []
    assert locator.pages("missing.pdf") == []
