import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { Product } from '../types';
import { CompareBar } from './CompareBar';
import { CompareModal, CompareTable } from './CompareTable';

afterEach(cleanup);

function makeProduct(id: string): Product {
  return {
    id,
    name: `产品${id}`,
    clause_name: `条款${id}.pdf`,
    category: 'medical',
    insurer: '测试保险',
    description: `${id}的说明`,
    min_premium: 100,
    max_premium: null,
    target_group: '30天-60周岁',
    highlights: ['亮点一', '亮点二'],
    status: 'active',
  } as unknown as Product;
}

describe('CompareBar', () => {
  it('未选中时不渲染', () => {
    const { container } = render(
      <CompareBar selected={[]} onRemove={() => {}} onClear={() => {}} onOpen={() => {}} />,
    );
    expect(container.firstChild).toBeNull();
  });

  it('选中产品后显示名称与移除入口', () => {
    render(
      <CompareBar
        selected={[makeProduct('p1')]}
        onRemove={() => {}}
        onClear={() => {}}
        onOpen={() => {}}
      />,
    );
    expect(screen.getByText('产品p1')).toBeDefined();
    expect(screen.getByRole('button', { name: /查看对比/ })).toBeDefined();
    // antd 会给两字按钮自动插空格（"清 空"）
    expect(screen.getByRole('button', { name: /清\s*空/ })).toBeDefined();
  });

  it('点击产品名触发移除，点击清空触发清空', () => {
    const onRemove = vi.fn();
    const onClear = vi.fn();
    render(
      <CompareBar
        selected={[makeProduct('p1')]}
        onRemove={onRemove}
        onClear={onClear}
        onOpen={() => {}}
      />,
    );

    fireEvent.click(screen.getByText('产品p1'));
    expect(onRemove).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole('button', { name: /清\s*空/ }));
    expect(onClear).toHaveBeenCalledTimes(1);
  });
});

describe('CompareTable / CompareModal', () => {
  it('空选中不渲染表格', () => {
    const { container } = render(<CompareTable selected={[]} />);
    expect(container.firstChild).toBeNull();
  });

  it('对比行字段齐全，多款产品并排', () => {
    render(<CompareTable selected={[makeProduct('p1'), makeProduct('p2')]} />);

    for (const label of ['保险类型', '承保公司', '参考保费', '适合人群', '产品亮点', '产品说明', '条款文件']) {
      expect(screen.getByText(label)).toBeDefined();
    }
    expect(screen.getAllByText('测试保险')).toHaveLength(4); // 表头×2 + 承保公司行×2
    expect(screen.getAllByText('¥100 起/年')).toHaveLength(2); // 两款产品同价
    expect(screen.getAllByText(/以实际投保试算为准/)).toHaveLength(2);
  });

  it('弹窗关闭后不再显示表格', () => {
    render(<CompareModal open selected={[makeProduct('p1')]} onClose={() => {}} />);
    expect(screen.getByText('产品对比')).toBeDefined();

    cleanup();
    render(<CompareModal open={false} selected={[makeProduct('p1')]} onClose={() => {}} />);
    expect(screen.queryByText('产品对比')).toBeNull();
  });
});
