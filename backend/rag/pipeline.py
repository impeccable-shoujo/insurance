import asyncio
from collections.abc import Sequence
from pathlib import Path
from uuid import uuid4

from langchain_core.documents import Document
from langchain_milvus import Milvus
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter
from mineru import MinerU

from core.config import APP_ROOT, settings
from core.llm import create_chat_model
from core.logging import get_logger
from infra.database import AsyncSessionFactory
from rag.filters import parent_id_filter, product_filter
from rag.models import ParentChunk, RagIngestState
from rag.repository import ParentChunkRepository, RagIngestStateRepository
from rag.text_guard import is_safe_rewrite

logger = get_logger(__name__)

MARKDOWN_OPTIMIZATION_PROMPT = """下面这份Markdown文档是从保险条款PDF解析得来，由于PDF中的各个小节是以表格形式存在，所以解析时出现错乱。你分析内容，帮我转为格式正确的Markdown，特别是标题编号要正确。
- 标题等级要从1级标题开始，逐层增加，目录和文档名不计入标题等级。
- 输出结果中不要包含正文开始之前的部分。
- 输出结果只包含Markdown正文，不要解释或代码围栏。
- 不要修改保险条款，尤其是金额、比例、期限和责任范围。
""".strip()


class RAGPipeline:
    def __init__(self, vector_store: Milvus) -> None:
        self._vector_store = vector_store
        self._mineru = MinerU(settings.mineru_token)
        self._model = create_chat_model(temperature=0, max_tokens=10000)
        self._markdown_splitter = MarkdownHeaderTextSplitter(
            headers_to_split_on=[
                ("#", "h1"),
                ("##", "h2"),
                ("###", "h3"),
                ("####", "h4"),
            ],
            strip_headers=True,
        )
        self._child_splitter = RecursiveCharacterTextSplitter(
            chunk_size=500,
            chunk_overlap=50,
            separators=["\n\n", "\n", "。", "；", ";", "，", ","],
            keep_separator="end",
        )

    async def ingest(self, product) -> None:
        # MinerU 解析与 LLM 改写都是同步阻塞调用，放进线程池，避免占用事件循环
        markdown = await asyncio.to_thread(self._parse_and_optimize, product.clause_name)
        parent_chunks, child_chunks = self._chunk(markdown, product)
        parent_ids = [str(parent.id) for parent in parent_chunks]
        old_ids = await self._prepare_parents(product.id, parent_ids, parent_chunks)
        try:
            await self._add_child_chunks(child_chunks)
        except Exception as exc:
            await self._delete_child_chunks(product.id, parent_ids)
            await self._fail_ingest(product.id, parent_ids, str(exc))
            raise
        await self._activate_parents(product.id, parent_ids)
        await self._cleanup_old(product.id, old_ids)

    def _parse_and_optimize(self, clause_name: str) -> str:
        file_path = Path(APP_ROOT) / "data" / "raw" / "kb" / clause_name
        if settings.mineru_enabled:
            try:
                raw_markdown = self._mineru.extract(str(file_path)).markdown
            except Exception as e:
                logger.warning(
                    "MinerU 解析失败，回退到本地 PDF 文本提取",
                    clause_name=clause_name,
                    error=str(e)[:200],
                )
                raw_markdown = self._extract_fallback(file_path)
        else:
            raw_markdown = self._extract_fallback(file_path)
        if not settings.rag_markdown_rewrite:
            return raw_markdown

        messages = [
            {"role": "system", "content": MARKDOWN_OPTIMIZATION_PROMPT},
            {"role": "user", "content": raw_markdown},
        ]
        for attempt in range(3):
            content = (self._model.invoke(messages).content or "").strip()
            if not content:
                logger.warning(
                    "LLM 返回空 Markdown，重试",
                    clause_name=clause_name,
                    attempt=attempt + 1,
                )
                continue
            if is_safe_rewrite(raw_markdown, content):
                return content
            logger.warning(
                "LLM 改写的数值或篇幅与原文不一致，丢弃本次结果",
                clause_name=clause_name,
                attempt=attempt + 1,
            )
        logger.warning("LLM 改写不可用，回退原始 Markdown", clause_name=clause_name)
        return raw_markdown

    def _extract_fallback(self, file_path: Path) -> str:
        from pypdf import PdfReader

        reader = PdfReader(str(file_path))
        return "\n\n".join(page.extract_text() or "" for page in reader.pages)

    def _chunk(self, markdown: str, product) -> tuple[list[ParentChunk], list[Document]]:
        sections = self._markdown_splitter.split_text(markdown)
        parent_chunks: list[ParentChunk] = []
        child_chunks: list[Document] = []

        for section in sections:
            section_path = list(section.metadata.values())
            parent = ParentChunk(
                id=uuid4(),
                product_id=product.id,
                content=section.page_content,
                section_path=section_path,
                clause_name=product.clause_name,
            )
            parent_chunks.append(parent)

            section.metadata = {
                "product_id": product.id,
                "parent_id": str(parent.id),
            }
            children = self._child_splitter.split_documents([section])
            section_header = "\n".join(section_path) + "\n"
            for child in children:
                child.page_content = section_header + child.page_content
                child_chunks.append(child)

        return parent_chunks, child_chunks

    async def _prepare_parents(
        self,
        product_id: int,
        parent_ids: Sequence[str],
        parent_chunks: list[ParentChunk],
    ) -> list[str]:
        async with AsyncSessionFactory() as session:
            async with session.begin():
                state_repository = RagIngestStateRepository(session)
                state = await state_repository.get(product_id)
                chunk_repository = ParentChunkRepository(session)
                existing_ids = await chunk_repository.list_ids_by_product(product_id)
                known_ids = list(state.active_parent_ids) if state else []
                incoming = set(parent_ids)
                old_ids = [
                    chunk_id
                    for chunk_id in dict.fromkeys([*known_ids, *existing_ids])
                    if chunk_id not in incoming
                ]
                if state is None:
                    state_repository.create(
                        RagIngestState(
                            product_id=product_id,
                            active_parent_ids=[],
                            pending_parent_ids=list(parent_ids),
                            status="pending",
                        )
                    )
                else:
                    state.status = "pending"
                    state.pending_parent_ids = list(parent_ids)
                    state.error = None
                chunk_repository.add_all(parent_chunks)
        return old_ids

    async def _add_child_chunks(self, child_chunks: list[Document]) -> None:
        if child_chunks:
            await asyncio.to_thread(self._vector_store.add_documents, child_chunks)

    async def _activate_parents(self, product_id: int, parent_ids: Sequence[str]) -> None:
        async with AsyncSessionFactory() as session:
            async with session.begin():
                state_repository = RagIngestStateRepository(session)
                state = await state_repository.get(product_id)
                if state is None:
                    state_repository.create(
                        RagIngestState(
                            product_id=product_id,
                            active_parent_ids=list(parent_ids),
                            status="active",
                        )
                    )
                    return
                state.active_parent_ids = list(parent_ids)
                state.pending_parent_ids = None
                state.status = "active"
                state.error = None

    async def _fail_ingest(
        self, product_id: int, pending_ids: Sequence[str], error: str
    ) -> None:
        async with AsyncSessionFactory() as session:
            async with session.begin():
                state_repository = RagIngestStateRepository(session)
                state = await state_repository.get(product_id)
                if state and list(state.pending_parent_ids or []) == list(pending_ids):
                    state.status = "failed"
                    state.error = error[:500]
                    state.pending_parent_ids = None
                await ParentChunkRepository(session).delete_by_ids(pending_ids)

    async def _delete_child_chunks(self, product_id: int, parent_ids: Sequence[str]) -> None:
        if not parent_ids:
            return
        expr = f"{product_filter(product_id)} and {parent_id_filter(parent_ids)}"
        try:
            await asyncio.to_thread(self._vector_store.delete, expr=expr)
        except Exception as exc:
            logger.warning("清理 Milvus 子块失败", product_id=product_id, error=str(exc)[:200])

    async def _cleanup_old(self, product_id: int, old_ids: Sequence[str]) -> None:
        if not old_ids:
            return
        await self._delete_child_chunks(product_id, old_ids)
        try:
            async with AsyncSessionFactory() as session:
                async with session.begin():
                    await ParentChunkRepository(session).delete_by_ids(old_ids)
        except Exception as exc:
            logger.warning("清理旧父块失败", product_id=product_id, error=str(exc)[:200])

    def close(self) -> None:
        self._mineru.close()
