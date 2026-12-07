from collections.abc import Sequence
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from modules.product.model import Product


class ProductRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def find_by_category(self, category: str | None = None) -> Sequence[Product]:
        conditions = [Product.status == "active"]
        if category:
            conditions.append(Product.category == category)
        result = await self.session.scalars(
            select(Product).where(*conditions).order_by(Product.id.asc())
        )
        return result.all()

    async def find_limited_by_category(
        self,
        category: str,
        premium_below: Decimal | None,
        limit: int,
    ) -> Sequence[Product]:
        conditions = [
            Product.status == "active",
            Product.category == category,
        ]
        if premium_below is not None:
            # 语义是「最低保费低于该预算」，参数名不要叫 premium_min，
            # 否则调用方会误以为是「保费下限」
            conditions.append(Product.min_premium < premium_below)
        result = await self.session.scalars(
            select(Product)
            .where(*conditions)
            .order_by(
                Product.min_premium.asc().nullslast(),
                Product.id.asc(),
            )
            .limit(limit)
        )
        return result.all()
