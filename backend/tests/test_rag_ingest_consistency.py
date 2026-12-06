import importlib
from contextlib import asynccontextmanager
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest

from rag.pipeline import RAGPipeline

pipeline_module = importlib.import_module("rag.pipeline")


class FakeSession:
    def __init__(self) -> None:
        self.added_chunks: list = []
        self.deleted_ids: list[str] = []

    @asynccontextmanager
    async def begin(self):
        yield self

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None


class FakeChunkRepository:
    def __init__(self, session: FakeSession) -> None:
        self.session = session

    def add_all(self, chunks: list) -> None:
        self.session.added_chunks.extend(chunks)

    async def delete_by_ids(self, ids: list[str]) -> None:
        self.session.deleted_ids.extend(ids)

    async def list_ids_by_product(self, product_id: int) -> list[str]:
        return []


class FakeState:
    def __init__(self, active_ids: list[str]) -> None:
        self.active_parent_ids = list(active_ids)
        self.pending_parent_ids: list[str] | None = None
        self.status = "active"
        self.error: str | None = None


class FakeStateRepository:
    def __init__(self, holder: SimpleNamespace) -> None:
        self.holder = holder

    async def get(self, product_id: int):
        return self.holder.state

    def create(self, state: FakeState) -> None:
        self.holder.state = state


class FakeVectorStore:
    def __init__(self, fail_on_add: bool = False) -> None:
        self.fail_on_add = fail_on_add
        self.added: list = []
        self.deleted: list[str] = []

    def add_documents(self, documents: list) -> None:
        if self.fail_on_add:
            raise RuntimeError("milvus unavailable")
        self.added.extend(documents)

    def delete(self, expr: str) -> None:
        self.deleted.append(expr)


def setup_pipeline(monkeypatch, old_id: str, fail_on_add: bool = False):
    session = FakeSession()
    holder = SimpleNamespace(state=FakeState([old_id]))
    monkeypatch.setattr(pipeline_module, "AsyncSessionFactory", lambda: session)
    monkeypatch.setattr(
        pipeline_module, "RagIngestStateRepository", lambda s: FakeStateRepository(holder)
    )
    monkeypatch.setattr(pipeline_module, "ParentChunkRepository", lambda s: FakeChunkRepository(session))

    new_id = str(uuid4())
    pipeline = RAGPipeline.__new__(RAGPipeline)
    monkeypatch.setattr(pipeline, "_parse_and_optimize", lambda clause_name: "# 保障\n正文")
    monkeypatch.setattr(
        pipeline,
        "_chunk",
        lambda markdown, product: (
            [SimpleNamespace(id=UUID(new_id))],
            [SimpleNamespace(metadata={"parent_id": new_id}, page_content="子块")],
        ),
    )
    store = FakeVectorStore(fail_on_add)
    pipeline._vector_store = store
    return pipeline, store, session, holder, new_id


@pytest.mark.asyncio
async def test_ingest_switches_version_only_after_children_written(monkeypatch) -> None:
    old_id = str(uuid4())
    pipeline, store, session, holder, new_id = setup_pipeline(monkeypatch, old_id)
    product = SimpleNamespace(id=42, clause_name="clause.pdf")

    await pipeline.ingest(product)

    assert holder.state.status == "active"
    assert holder.state.active_parent_ids == [new_id]
    assert holder.state.pending_parent_ids is None
    assert len(store.added) == 1
    assert any(old_id in expr for expr in store.deleted)
    assert old_id in session.deleted_ids
    assert new_id not in session.deleted_ids


@pytest.mark.asyncio
async def test_failed_child_write_rolls_back_without_touching_active_version(monkeypatch) -> None:
    old_id = str(uuid4())
    pipeline, store, session, holder, new_id = setup_pipeline(
        monkeypatch, old_id, fail_on_add=True
    )
    product = SimpleNamespace(id=42, clause_name="clause.pdf")

    with pytest.raises(RuntimeError, match="milvus unavailable"):
        await pipeline.ingest(product)

    assert holder.state.status == "failed"
    assert holder.state.active_parent_ids == [old_id]
    assert holder.state.error == "milvus unavailable"
    assert new_id in session.deleted_ids
    assert old_id not in session.deleted_ids


def test_rewrite_switch_returns_raw_markdown(monkeypatch) -> None:
    settings = pipeline_module.settings
    monkeypatch.setattr(settings, "rag_markdown_rewrite", False)
    monkeypatch.setattr(settings, "mineru_enabled", True)
    pipeline = RAGPipeline.__new__(RAGPipeline)
    pipeline._mineru = SimpleNamespace(
        extract=lambda path: SimpleNamespace(markdown="原始条款正文")
    )

    assert pipeline._parse_and_optimize("clause.pdf") == "原始条款正文"


def test_unsafe_llm_rewrite_falls_back_to_raw(monkeypatch) -> None:
    settings = pipeline_module.settings
    monkeypatch.setattr(settings, "rag_markdown_rewrite", True)
    monkeypatch.setattr(settings, "mineru_enabled", True)
    raw = "住院治疗 30 天以内，赔付 ¥100,000 元，免赔额 1,000 元。\n等待期 90 天。"
    pipeline = RAGPipeline.__new__(RAGPipeline)
    pipeline._mineru = SimpleNamespace(extract=lambda path: SimpleNamespace(markdown=raw))
    pipeline._model = SimpleNamespace(
        invoke=lambda messages: SimpleNamespace(
            content="住院治疗 30 天以内，赔付 ¥10,000 元，免赔额 1,000 元。\n等待期 90 天。"
        )
    )

    assert pipeline._parse_and_optimize("clause.pdf") == raw
