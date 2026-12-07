from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from infra.database import get_session
from modules.product.model import Product
from modules.product.schema import ProductResponse
from modules.product.service import ProductService

router = APIRouter(prefix="/products", tags=["products"])


def get_product_service(session: AsyncSession = Depends(get_session)) -> ProductService:
    return ProductService(session)


@router.get("/candidates", response_model=list[ProductResponse])
async def list_candidates(
    categories: Annotated[list[str], Query(min_length=1)],
    premium_below: Annotated[Decimal | None, Query(gt=0)] = None,
    limit_per_category: Annotated[int, Query(ge=1, le=10)] = 5,
    service: ProductService = Depends(get_product_service),
) -> list[Product]:
    """内部选品接口（Agent 工具与联调使用）。

    只返回上架产品，字段与 /products 一致；`premium_below` 表示「最低保费低于该预算」。
    """
    return await service.list_candidates(
        categories=categories,
        premium_below=premium_below,
        limit_per_category=limit_per_category,
    )


@router.get("", response_model=list[ProductResponse])
async def list_products(
    category: str | None = None,
    service: ProductService = Depends(get_product_service),
) -> list[ProductResponse]:
    return await service.list_products(category)
