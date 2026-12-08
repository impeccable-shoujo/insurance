import { DeleteOutlined, SwapOutlined } from '@ant-design/icons';
import { Button } from 'antd';

import type { Product } from '../types';

/**
 * 底部浮动对比栏：选中至少 1 款时出现，支持单个移除与一键清空。
 */
export function CompareBar({
  selected,
  onRemove,
  onClear,
  onOpen,
}: {
  selected: Product[];
  onRemove: (product: Product) => void;
  onClear: () => void;
  onOpen: () => void;
}) {
  if (selected.length === 0) return null;
  return (
    <div className="compare-bar" role="status" aria-label="产品对比栏">
      <span className="compare-bar__icon"><SwapOutlined /></span>
      <div className="compare-bar__items">
        {selected.map((product) => (
          <button
            key={product.id}
            type="button"
            className="compare-bar__item"
            title="点击移除"
            onClick={() => onRemove(product)}
          >
            <span>{product.name}</span>
            <DeleteOutlined />
          </button>
        ))}
      </div>
      <div className="compare-bar__actions">
        <Button size="small" onClick={onClear}>清空</Button>
        <Button size="small" type="primary" onClick={onOpen}>
          查看对比{selected.length > 1 ? `（${selected.length}）` : ''}
        </Button>
      </div>
    </div>
  );
}
