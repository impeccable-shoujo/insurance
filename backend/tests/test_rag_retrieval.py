import importlib
from types import SimpleNamespace
from uuid import uuid4

import pytest

from rag.retriever import ParentChunkRetriever, create_reranker

retriever_module = importlib.import_module("rag.retriever")


class FakeVectorStore:
    def __init__(self, children: list) -> None:
        self.children = children
        self.calls: dict = {}

    async def asimilarity_search(self, **kwargs) -> list:
        self.calls = kwargs
        return self.children


class FakeSession:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None


class FakeRepository:
    def __init__(self, parents: list) -> None:
        self.parents = parents
        self.requested_ids: list[str] = []

    async def list_by_ids(self, ids):
        self.requested_ids = list(ids)
        return self.parents


class FakeStateRepository:
    def __init__(self, active_ids: list[str] | None) -> None:
        self.active_ids = active_ids

    async def get(self, product_id):
        if self.active_ids is None:
            return None
        return SimpleNamespace(active_parent_ids=self.active_ids)


def make_child(parent_id: str) -> SimpleNamespace:
    return SimpleNamespace(metadata={"parent_id": parent_id})


def make_parent(parent_id: str, section_path: list[str] | None = None) -> SimpleNamespace:
    return SimpleNamespace(
        id=parent_id,
        content=f"content of {parent_id}",
        section_path=section_path or [],
    )


@pytest.fixture
def patch_parent_store(monkeypatch):
    def apply(parents, active_ids=None):
        repo = FakeRepository(parents)
        monkeypatch.setattr(retriever_module, "AsyncSessionFactory", lambda: FakeSession())
        monkeypatch.setattr(retriever_module, "ParentChunkRepository", lambda session: repo)
        monkeypatch.setattr(
            retriever_module,
            "RagIngestStateRepository",
            lambda session: FakeStateRepository(active_ids),
        )
        return repo

    return apply


def test_rag_package_import_does_not_connect_milvus() -> None:
    import rag

    assert rag.get_vector_store.cache_info().currsize == 0
    assert rag.get_pipeline.cache_info().currsize == 0
    assert rag.get_retriever.cache_info().currsize == 0


def test_reranker_uses_dashscope_model() -> None:
    function = create_reranker("等待期是多少天")

    assert function.name == "dashscope_semantic_ranker"
    assert function.params["model_name"] == "gte-rerank-v2"
    assert function.params["queries"] == ["等待期是多少天"]


@pytest.mark.asyncio
async def test_retrieve_filters_by_product_id_and_deduplicates_parents(
    monkeypatch, patch_parent_store
) -> None:
    parent_ids = [str(uuid4()), str(uuid4())]
    children = [make_child(parent_ids[0]), make_child(parent_ids[0]), make_child(parent_ids[1])]
    repo = patch_parent_store([make_parent(pid) for pid in parent_ids])
    store = FakeVectorStore(children)
    retriever = ParentChunkRetriever(store)

    result = await retriever.retrieve("等待期", 3, 42)

    assert store.calls["k"] == 3
    assert store.calls["expr"] == "product_id == 42"
    assert store.calls["fetch_k"] == 10
    assert repo.requested_ids == parent_ids
    assert [chunk.id for chunk in result] == parent_ids


@pytest.mark.asyncio
async def test_retrieve_skips_missing_parent_chunks(monkeypatch, patch_parent_store) -> None:
    kept_id = str(uuid4())
    missing_id = str(uuid4())
    repo = patch_parent_store([make_parent(kept_id)])
    retriever = ParentChunkRetriever(FakeVectorStore([make_child(kept_id), make_child(missing_id)]))

    result = await retriever.retrieve("免责条款", 3, 7)

    assert [chunk.id for chunk in result] == [kept_id]
    assert missing_id in repo.requested_ids


@pytest.mark.asyncio
async def test_retrieve_returns_empty_without_querying_postgres(
    monkeypatch, patch_parent_store
) -> None:
    repo = patch_parent_store([])
    retriever = ParentChunkRetriever(FakeVectorStore([]))

    result = await retriever.retrieve("无结果", 3, 1)

    assert result == []
    assert repo.requested_ids == []


@pytest.mark.asyncio
async def test_retrieve_only_returns_active_ingest_version(patch_parent_store) -> None:
    active_id = str(uuid4())
    stale_id = str(uuid4())
    patch_parent_store(
        [make_parent(active_id), make_parent(stale_id)], active_ids=[active_id]
    )
    store = FakeVectorStore([make_child(active_id), make_child(stale_id)])

    result = await ParentChunkRetriever(store).retrieve("等待期", 3, 42)

    assert [chunk.id for chunk in result] == [active_id]


@pytest.mark.asyncio
async def test_retrieve_with_section_filters_parents_by_section_path(
    monkeypatch, patch_parent_store
) -> None:
    """带 section 时超量召回，命中后按 section_path 子串过滤。"""
    excluded_id = str(uuid4())
    included_id = str(uuid4())
    excluded = make_parent(excluded_id, section_path=["保险责任", "等待期"])
    included = make_parent(included_id, section_path=["责任免除", "责任免除的情形"])
    patch_parent_store([excluded, included])
    store = FakeVectorStore([make_child(excluded_id), make_child(included_id)])

    result = await ParentChunkRetriever(store).retrieve("哪些情况不赔", 3, 42, section="责任免除")

    # 超量召回：k=3 时召回 12 个子块
    assert store.calls["k"] == 12
    assert [chunk.id for chunk in result] == [included_id]


@pytest.mark.asyncio
async def test_retrieve_with_section_falls_back_to_content_search(
    monkeypatch, patch_parent_store
) -> None:
    """section_path 全部落空时，退回正文 ILIKE 直查，而不是返回空。"""
    orphan_id = str(uuid4())
    orphan = make_parent(orphan_id, section_path=["保险责任"])
    fallback = SimpleNamespace(
        id=str(uuid4()),
        content="本合同的责任免除情形包括故意行为。",
        section_path=["附则"],
    )
    repo = patch_parent_store([orphan])

    async def search_by_content(product_id, keyword, active_ids, limit):
        assert keyword == "责任免除"
        return [fallback]

    repo.search_by_content = search_by_content
    store = FakeVectorStore([make_child(orphan_id)])

    result = await ParentChunkRetriever(store).retrieve("哪些情况不赔", 3, 42, section="责任免除")

    assert [chunk.id for chunk in result] == [fallback.id]


@pytest.mark.asyncio
async def test_retrieve_section_respects_recall_limit(monkeypatch, patch_parent_store) -> None:
    """命中章节的父块按相关性顺序截断到 k 个。"""
    ids = [str(uuid4()) for _ in range(5)]
    parents = [make_parent(pid, section_path=["责任免除"]) for pid in ids]
    patch_parent_store(parents)
    store = FakeVectorStore([make_child(pid) for pid in ids])

    result = await ParentChunkRetriever(store).retrieve("免责", 2, 42, section="责任免除")

    assert [chunk.id for chunk in result] == ids[:2]


def test_milvus_filters_reject_unsafe_values() -> None:
    from rag.filters import parent_id_filter, product_filter

    assert product_filter(42) == "product_id == 42"
    with pytest.raises(TypeError):
        product_filter("42 or 1 == 1")
    assert parent_id_filter([str(uuid4())]).startswith("parent_id in [")
    with pytest.raises(ValueError):
        parent_id_filter(["not-a-uuid"])
