from collections.abc import Sequence
from uuid import UUID


def product_filter(product_id: int) -> str:
    if isinstance(product_id, bool) or not isinstance(product_id, int):
        raise TypeError("product_id 必须是整数")
    return f"product_id == {product_id}"


def parent_id_filter(parent_ids: Sequence[str]) -> str:
    values: list[str] = []
    for parent_id in parent_ids:
        UUID(parent_id)
        values.append(f"'{parent_id}'")
    return f"parent_id in [{', '.join(values)}]"
