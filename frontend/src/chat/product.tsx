import { ShoppingCartOutlined } from '@ant-design/icons';
import { Button } from 'antd';
import { useState } from 'react';

import { formatCategoryLabel } from '../categoryLabels';
import type { AdditionalInfo, AdditionalProduct } from '../types';
import {
  hasOwn,
  PRODUCT_STATUS_LABELS,
  productPlanStatus,
  productIdOf,
  textOf,
  type ApplyProductTarget,
  type ProductPlanStatus,
} from './shared';

export function ProductInfoPanel({
  info,
  onApplyProduct,
  planItemStatuses,
}: {
  info: AdditionalInfo[] | undefined;
  onApplyProduct: (target: ApplyProductTarget) => void;
  planItemStatuses: Record<string, ProductPlanStatus>;
}) {
  const groups = (info ?? []).filter((item): item is Extract<AdditionalInfo, { type: 'products' }> =>
    item.type === 'products',
  );
  if (groups.length === 0) return null;
  return (
    <div className="additional-products">
      {groups.map((group, groupIndex) => (
        <section key={`${group.title}-${groupIndex}`}>
          <h4>{group.title}</h4>
          <div className="additional-product-grid">
            {group.products.map((product, index) => (
              <ProductInfoCard
                product={product}
                key={textOf(product.product_id ?? product.id ?? index)}
                onApplyProduct={onApplyProduct}
                planItemStatuses={planItemStatuses}
              />
            ))}
          </div>
        </section>
      ))}
    </div>
  );
}

function ProductInfoCard({
  product,
  onApplyProduct,
  planItemStatuses,
}: {
  product: AdditionalProduct;
  onApplyProduct: (target: ApplyProductTarget) => void;
  planItemStatuses: Record<string, ProductPlanStatus>;
}) {
  const name = textOf(product.name ?? product.product_name ?? '保险产品');
  const premium = product.annual_premium_budget ?? product.min_premium;
  const reason = product.recommendation_reason ?? product.reason;
  const status = productPlanStatus(product.status);
  const productId = productIdOf(product);
  const planId = textOf(product.plan_id).trim() || null;
  const itemId = textOf(product.id).trim() || null;
  const showApplyStatus = hasOwn(product, 'status') && hasOwn(product, 'plan_id') && status !== null;
  const displayStatus = showApplyStatus
    ? itemId ? planItemStatuses[itemId] ?? status : status
    : null;
  return (
    <article className="additional-product-card">
      <ProductInfoImage
        imageUrl={product.image_url}
        name={name}
        category={product.category}
      />
      <div className="additional-product-card__body">
        <div className="additional-product-card__title">
          <strong>{name}</strong>
          {product.category ? <span>{formatCategoryLabel(product.category)}</span> : null}
        </div>
        {product.description ? <p>{textOf(product.description)}</p> : null}
        {reason ? <p>{textOf(reason)}</p> : null}
        {Array.isArray(product.highlights) && product.highlights.length ? (
          <ul>
            {product.highlights.slice(0, 3).map((highlight) => (
              <li key={highlight}>{highlight}</li>
            ))}
          </ul>
        ) : null}
        {premium ? <small>预算参考：¥{textOf(premium)} / 年</small> : null}
        {displayStatus ? (
          <ProductStatusAction
            productId={productId}
            planId={planId}
            itemId={itemId}
            status={displayStatus}
            onApplyProduct={onApplyProduct}
          />
        ) : null}
      </div>
    </article>
  );
}

function ProductInfoImage({
  imageUrl,
  name,
  category,
}: {
  imageUrl?: string | null;
  name: string;
  category?: string;
}) {
  const [imageFailed, setImageFailed] = useState(false);
  const fallback = category ? formatCategoryLabel(category) : name.slice(0, 4);
  return (
    <div className="additional-product-card__image">
      {imageUrl && !imageFailed ? (
        <img
          src={imageUrl}
          alt={name}
          loading="lazy"
          referrerPolicy="no-referrer"
          onError={() => setImageFailed(true)}
        />
      ) : (
        <span>{fallback}</span>
      )}
    </div>
  );
}

export function ProductStatusAction({
  productId,
  planId,
  itemId,
  status,
  onApplyProduct,
}: {
  productId: string | null;
  planId: string | null;
  itemId: string | null;
  status: ProductPlanStatus;
  onApplyProduct: (target: ApplyProductTarget) => void;
}) {
  const canApply = status !== 'insured' && productId !== null && planId !== null && itemId !== null;
  return (
    <div className="product-status-row">
      <span className={`product-status product-status--${status}`}>
        {PRODUCT_STATUS_LABELS[status]}
      </span>
      {status === 'insured' ? (
        <span className="product-status-note">已完成投保</span>
      ) : (
        <Button
          size="small"
          type={status === 'uninsured' ? 'primary' : 'default'}
          icon={<ShoppingCartOutlined />}
          disabled={!canApply}
          onClick={() => {
            if (productId && planId && itemId) onApplyProduct({ productId, planId, itemId });
          }}
        >
          {status === 'uninsured' ? '去投保' : '继续投保'}
        </Button>
      )}
    </div>
  );
}
