from types import SimpleNamespace
from uuid import uuid4

import pytest

from agents import tools


class FakeSession:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None


class FakeLocator:
    def __init__(self, page_range) -> None:
        self.page_range = page_range

    def locate(self, clause_name, content):
        return self.page_range


@pytest.fixture
def patch_tool_env(monkeypatch):
    """patch 检索器 / 产品查询 / 页码对齐 / stream writer。"""

    def apply(chunks, clause_no, page_range):
        locator = FakeLocator(page_range)
        monkeypatch.setattr(tools, "_get_page_locator", lambda: locator)

        class FakeRetriever:
            async def retrieve(self, query, k, product_id, section=None):
                return chunks

        async def fake_clause_no(product_id):
            return clause_no

        monkeypatch.setattr(tools, "_product_clause_no", fake_clause_no)

        import rag

        monkeypatch.setattr(rag, "get_retriever", lambda: FakeRetriever())

        events: list[dict] = []
        monkeypatch.setattr(tools, "get_stream_writer", lambda: events.append)
        return events

    return apply


def make_chunk(clause_name="星辰守护条款.pdf"):
    return SimpleNamespace(
        id=uuid4(),
        clause_name=clause_name,
        section_path=["责任免除"],
        content="本合同的等待期为180天。",
    )


@pytest.mark.asyncio
async def test_query_product_clause_attaches_clause_no_and_pages(patch_tool_env) -> None:
    events = patch_tool_env([make_chunk()], "C00000000000001", (3, 5))

    result = await tools.query_product_clause.ainvoke(
        {"query": "等待期", "product_id": 1}
    )

    assert "[ref-001]" in result
    assert len(events) == 1
    sources = events[0]["data"]
    assert sources["ref-001"]["clause_no"] == "C00000000000001"
    assert sources["ref-001"]["page_start"] == 3
    assert sources["ref-001"]["page_end"] == 5


@pytest.mark.asyncio
async def test_query_product_clause_omits_missing_metadata(patch_tool_env) -> None:
    events = patch_tool_env([make_chunk()], None, None)

    await tools.query_product_clause.ainvoke({"query": "等待期", "product_id": 1})

    sources = events[0]["data"]
    assert "clause_no" not in sources["ref-001"]
    assert "page_start" not in sources["ref-001"]
    assert "page_end" not in sources["ref-001"]
    # 基础字段不受影响
    assert sources["ref-001"]["section_path"] == ["责任免除"]
    assert sources["ref-001"]["content"] == "本合同的等待期为180天。"
