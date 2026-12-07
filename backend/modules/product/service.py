from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from modules.product.model import Product
from modules.product.repository import ProductRepository
from modules.product.schema import ProductResponse


class ProductService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repository = ProductRepository(session)

    async def list_products(self, category: str | None = None) -> list[ProductResponse]:
        products = await self.repository.find_by_category(category)
        return [ProductResponse.model_validate(product) for product in products]

    async def list_candidates(
        self,
        categories: list[str],
        premium_below: Decimal | None,
        limit_per_category: int,
    ) -> list[Product]:
        candidate_products: list[Product] = []
        for category in dict.fromkeys(categories):
            products = await self.repository.find_limited_by_category(
                category=category,
                premium_below=premium_below,
                limit=limit_per_category,
            )
            candidate_products.extend(products)
        return candidate_products
