import { cleanup, render } from '@testing-library/react';
import { afterEach, describe, expect, it } from 'vitest';

import type { AdditionalPolicy } from '../types';
import { PolicyPrintView, policyWatermark } from './PolicyPrintView';

afterEach(cleanup);

function makePolicy(overrides: Partial<AdditionalPolicy> = {}): AdditionalPolicy {
  return {
    id: 'pol-1',
    policy_number: 'POL20261209001',
    status: 'active',
    insured_name: '张小明',
    insured_phone: '13800000000',
    effective_at: '2026-12-01T00:00:00Z',
    expires_at: '2027-12-01T00:00:00Z',
    coverage_amount: 500000,
    premium_amount: 1200,
    product: { name: '百万医疗B款', category: 'medical' },
    ...overrides,
  } as unknown as AdditionalPolicy;
}

describe('PolicyPrintView', () => {
  it('渲染保单要素表', () => {
    const { container } = render(<PolicyPrintView policy={makePolicy()} />);

    const text = container.textContent ?? '';
    expect(text).toContain('安心保 · 电子保单（参考版）');
    expect(text).toContain('POL20261209001');
    expect(text).toContain('生效中');
    expect(text).toContain('百万医疗B款');
    expect(text).toContain('张小明');
    expect(text).toContain('2026-12-01 至 2027-12-01');
    expect(text).toContain('¥500,000');
    expect(text).toContain('¥1,200 / 年');
    expect(text).toContain('不构成投保或理赔依据');
    expect(container.querySelectorAll('.print-watermark')).toHaveLength(0);
  });

  it('待生效保单显示"尚未生效"水印', () => {
    const { container } = render(<PolicyPrintView policy={makePolicy({ status: 'pending' })} />);
    const watermark = container.querySelector('.print-watermark');
    expect(watermark).not.toBeNull();
    expect(watermark?.textContent).toBe('尚未生效');
  });

  it('已失效保单显示"已失效"水印', () => {
    const { container } = render(<PolicyPrintView policy={makePolicy({ status: 'expired' })} />);
    expect(container.querySelector('.print-watermark')?.textContent).toBe('已失效');
  });

  it('字段为空时显示"未填写"占位', () => {
    const { container } = render(
      <PolicyPrintView
        policy={makePolicy({ insured_name: undefined, policy_number: undefined, product: undefined })}
      />,
    );
    // 保单号、产品名称、被保人三处占位
    expect((container.textContent ?? '').split('未填写').length - 1).toBe(3);
  });
});

describe('policyWatermark', () => {
  it('状态映射', () => {
    expect(policyWatermark('pending')).toBe('尚未生效');
    expect(policyWatermark('expired')).toBe('已失效');
    expect(policyWatermark('terminated')).toBe('已失效');
    expect(policyWatermark('active')).toBeNull();
    expect(policyWatermark(undefined)).toBeNull();
  });
});
