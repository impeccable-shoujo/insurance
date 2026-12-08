import { Button, Modal } from 'antd';
import type { ReactNode } from 'react';

import { CATEGORY_LABELS } from '../categoryLabels';
import type { Product } from '../types';

function premiumText(product: Product): string {
  const base = `¥${product.min_premium.toLocaleString('zh-CN')} 起/年`;
  return product.max_premium ? `${base}，至 ¥${product.max_premium.toLocaleString('zh-CN')}/年` : base;
}

/**
 * 并排对比表：表头为产品列，首列为字段名。纯结构化字段，
 * 保费为参考起价（非报价），标注"以实际投保试算为准"。
 */
export function CompareTable({ selected }: { selected: Product[] }) {
  if (selected.length === 0) return null;
  const rows: Array<{ label: string; render: (product: Product) => ReactNode }> = [
    { label: '保险类型', render: (product) => CATEGORY_LABELS[product.category] },
    { label: '承保公司', render: (product) => product.insurer },
    {
      label: '参考保费',
      render: (product) => (
        <span className="compare-table__premium">
          {premiumText(product)}
          <small>以实际投保试算为准</small>
        </span>
      ),
    },
    { label: '适合人群', render: (product) => product.target_group },
    {
      label: '产品亮点',
      render: (product) => <ul className="compare-table__highlights">{product.highlights.map((item) => <li key={item}>{item}</li>)}</ul>,
    },
    { label: '产品说明', render: (product) => product.description },
    { label: '条款文件', render: (product) => product.clause_name },
  ];

  return (
    <div className="compare-table-wrap" aria-label="产品对比表">
      <table className="compare-table">
        <thead>
          <tr>
            <th scope="row" className="compare-table__field-head">对比项</th>
            {selected.map((product) => (
              <th key={product.id} scope="col">
                <strong>{product.name}</strong>
                <small>{product.insurer}</small>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.label}>
              <th scope="row">{row.label}</th>
              {selected.map((product) => (
                <td key={product.id}>{row.render(product)}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/**
 * 对比表所在的宽弹窗。
 */
export function CompareModal({
  open,
  selected,
  onClose,
}: {
  open: boolean;
  selected: Product[];
  onClose: () => void;
}) {
  return (
    <Modal
      open={open}
      title="产品对比"
      footer={<Button type="primary" onClick={onClose}>关闭对比</Button>}
      onCancel={onClose}
      width={selected.length > 2 ? 960 : 760}
      className="compare-modal"
    >
      <CompareTable selected={selected} />
    </Modal>
  );
}
