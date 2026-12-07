export interface ApplyProductTarget {
  productId: string;
  planId: string;
  itemId: string;
}

export function applyPath(target: ApplyProductTarget): string {
  const params = new URLSearchParams({
    product_id: target.productId,
    plan_id: target.planId,
    item_id: target.itemId,
  });
  return `/apply?${params.toString()}`;
}