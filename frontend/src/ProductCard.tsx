import { CheckCircleOutlined, RightOutlined, SwapOutlined, TeamOutlined } from '@ant-design/icons';
import { Button } from 'antd';
import { useState } from 'react';

import { CATEGORY_LABELS } from './categoryLabels';
import type { Product } from './types';

interface ProductCardProps {
  product: Product;
  inCompare: boolean;
  onView: (product: Product) => void;
  onToggleCompare: (product: Product) => void;
}

export function ProductCard({ product, inCompare, onView, onToggleCompare }: ProductCardProps) {
  const [imageFailed, setImageFailed] = useState(false);

  return (
    <article className="product-card">
      <div className="product-card__main">
        <div className="product-card__media">
          {!imageFailed && product.image_url ? (
            <img
              src={product.image_url}
              alt=""
              loading="lazy"
              referrerPolicy="no-referrer"
              onError={() => setImageFailed(true)}
            />
          ) : (
            <span>{CATEGORY_LABELS[product.category]}</span>
          )}
          <strong>{CATEGORY_LABELS[product.category]}</strong>
        </div>
        <div className="product-card__summary">
          <h3 title={product.name}>{product.name}</h3>
          <p className="product-card__insurer">{product.insurer}</p>
          <p className="product-card__description">{product.description}</p>
        </div>
      </div>
      <div className="product-card__audience">
        <TeamOutlined />
        <span>适合人群：{product.target_group}</span>
      </div>
      <ul className="product-card__highlights">
        {product.highlights.slice(0, 3).map((highlight) => (
          <li key={highlight}>
            <CheckCircleOutlined />
            <span>{highlight}</span>
          </li>
        ))}
      </ul>
      <div className="product-card__footer">
        <div>
          <span>年缴保费参考</span>
          <strong>¥{product.min_premium.toLocaleString('zh-CN')}</strong>
          <small>起</small>
        </div>
        <div className="product-card__actions">
          <Button
            type="link"
            size="small"
            className={inCompare ? 'product-card__compare is-active' : 'product-card__compare'}
            icon={<SwapOutlined />}
            onClick={() => onToggleCompare(product)}
          >
            {inCompare ? '移出对比' : '加入对比'}
          </Button>
          <Button type="link" onClick={() => onView(product)}>
            查看详情 <RightOutlined />
          </Button>
        </div>
      </div>
    </article>
  );
}
