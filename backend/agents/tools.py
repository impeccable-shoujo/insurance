import asyncio
from decimal import Decimal

from fastapi.encoders import jsonable_encoder
from langchain.tools import ToolRuntime, tool
from langgraph.config import get_stream_writer
from langgraph.types import interrupt
from sqlalchemy import select

from agents.schemas import InsuranceAgentContext
from infra.database import AsyncSessionFactory
from modules.insurance_plan.schemas import InsurancePlanCreate
from modules.insurance_plan.service import InsurancePlanService
from modules.product.model import Product
from modules.product.schema import ProductResponse
from modules.product.service import ProductService

_page_locator = None


def _get_page_locator():
    """懒加载页码对齐器：pypdf 读取与页文本缓存只初始化一次。"""
    global _page_locator
    if _page_locator is None:
        from rag.page_locator import PageLocator

        _page_locator = PageLocator()
    return _page_locator


async def _product_clause_no(product_id: int) -> str | None:
    async with AsyncSessionFactory() as session:
        return await session.scalar(
            select(Product.clause_no).where(Product.id == product_id)
        )


@tool
async def query_candidate_products(
    categories: list[str],
    premium_below: Decimal | None = None,
    limit_per_category: int = 5,
) -> list[dict]:
    """根据险种和保费上限查询可用于推荐的候选保险产品。

    当用户咨询具体保险产品或需要保险产品推荐时使用。

    Args:
        categories: 产品分类列表，可选值为 medical、critical_illness、life、accident。
        premium_below: 年缴保费预算上限，只返回最低保费低于该值的产品。
        limit_per_category: 每个险种最多返回的产品数量，可选参数，默认5。
    """
    async with AsyncSessionFactory() as session:
        service = ProductService(session)
        products = await service.list_candidates(
            categories=categories,
            premium_below=premium_below,
            limit_per_category=limit_per_category,
        )
        return jsonable_encoder([ProductResponse.model_validate(p) for p in products])


@tool
async def save_insurance_plan(
    plan: InsurancePlanCreate,
    runtime: ToolRuntime[InsuranceAgentContext],
) -> dict[str, str]:
    """请用户确认后，保存当前保险推荐方案。

    查询候选产品后，根据用户画像生成保险组合方案，先请用户确认再保存到数据库。
    """
    decision = interrupt(
        {
            "plan": plan.model_dump(mode="json"),
            "confirm_info": "是否确认保存这份保险推荐方案？",
            "action": ["approve", "reject"],
        }
    )

    if decision.get("action") != "approve":
        return {"message": f"用户取消保存保险方案, 原因: {decision.get('reject_reason')}"}

    async with AsyncSessionFactory() as session:
        service = InsurancePlanService(session)
        plan_id = await service.create_plan(
            user_id=runtime.context.user_id,
            data=plan,
        )
    return {"plan_id": str(plan_id), "message": "保险方案保存成功"}


@tool
async def query_product_clause(
    query: str, product_id: int, k: int = 3, section: str | None = None
) -> str:
    """查询指定保险产品的条款内容。

    当用户询问某个保险产品的保障责任、等待期、免责条款等条款相关问题，且已知产品ID时使用。

    Args:
        query: 需要从保险条款中查询的问题。
        product_id: 保险产品ID。
        k: 返回的条款片段数量，默认3。
        section: 章节关键词，可选。用户询问免责、除外责任、不保范围、
            等待期、既往症等"什么情况不赔/不保"类问题时，传入对应章节名
            （如"责任免除"、"等待期"），只在条款的该章节内检索。
    """
    from rag import get_retriever

    chunks = await get_retriever().retrieve(query, k, product_id, section=section)
    if not chunks:
        return "没有查询到相关保险条款。"

    clause_no = await _product_clause_no(product_id)
    locator = _get_page_locator()
    sources = {}
    for i, chunk in enumerate(chunks, start=1):
        # 页码对齐需要解析整份 PDF（首次每个条款一次），同步解析会阻塞事件循环
        page_range = await asyncio.to_thread(
            locator.locate, chunk.clause_name, chunk.content
        )
        source = {
            "clause_name": chunk.clause_name,
            "section_path": chunk.section_path,
            "content": chunk.content,
        }
        # 注册号/页码取不到时缺省键而不是塞 null，前端按"无该字段"处理
        if clause_no:
            source["clause_no"] = clause_no
        if page_range:
            source["page_start"], source["page_end"] = page_range
        sources[f"ref-{i:03d}"] = source

    writer = get_stream_writer()
    writer({"type": "additional_info", "data": sources})

    return "\n\n".join(
        f"[{ref_id}] 章节：{' > '.join(source['section_path'])}\n内容：{source['content']}"
        for ref_id, source in sources.items()
    )
