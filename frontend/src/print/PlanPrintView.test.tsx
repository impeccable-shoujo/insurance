import { cleanup, render } from '@testing-library/react';
import { afterEach, describe, expect, it } from 'vitest';

import { PlanPrintView, PrintShell } from './PlanPrintView';

afterEach(cleanup);

const PLAN = {
  plan_name: '家庭支柱保障方案',
  summary: '覆盖重疾、意外与医疗三大风险。',
  annual_premium_budget: 6000,
  insured_profile: { 年龄: 32, 职业: '程序员', 家庭角色: '家庭支柱' },
  items: [
    {
      id: 'item-1',
      name: '重疾险A款',
      category: 'critical_illness',
      annual_premium_budget: 3000,
      recommendation_reason: '覆盖高发重疾，保额充足',
      priority: 2,
    },
    {
      id: 'item-2',
      name: '百万医疗B款',
      category: 'medical',
      annual_premium_budget: 600,
      reason: '报销住院费用',
      priority: 1,
    },
  ],
};

describe('PlanPrintView', () => {
  it('渲染方案名、画像、预算与按 priority 排序的产品表', () => {
    const { container } = render(<PlanPrintView plan={PLAN} />);

    const text = container.textContent ?? '';
    expect(text).toContain('安心保 · 家庭支柱保障方案');
    expect(text).toContain('生成日期');
    expect(text).toContain('覆盖重疾、意外与医疗三大风险。');
    expect(text).toContain('¥6,000 / 年');
    expect(text).toContain('年龄');
    expect(text).toContain('家庭支柱');
    expect(text).toContain('推荐产品组合（2 项）');

    const rows = container.querySelectorAll('tbody tr');
    expect(rows).toHaveLength(2);
    expect(rows[0]?.textContent).toContain('百万医疗B款'); // priority 1 在前
    expect(rows[1]?.textContent).toContain('重疾险A款');
    expect(rows[1]?.textContent).toContain('覆盖高发重疾，保额充足');
  });

  it('reason 与 recommendation_reason 两种字段名都兼容', () => {
    const { container } = render(<PlanPrintView plan={PLAN} />);
    expect(container.textContent).toContain('报销住院费用');
  });

  it('无产品项时显示占位', () => {
    const { container } = render(<PlanPrintView plan={{ plan_name: '空方案' }} />);
    expect(container.textContent).toContain('方案暂未包含产品项。');
  });

  it('每页底部渲染免责声明', () => {
    const { container } = render(<PlanPrintView plan={PLAN} />);
    expect(container.textContent).toContain('本文件由「安心保」AI 顾问生成');
  });
});

describe('PrintShell', () => {
  it('传入 watermark 时渲染水印文字', () => {
    const { container } = render(
      <PrintShell title="电子保单" documentTag="保单号 X" watermark="尚未生效">
        <p>正文</p>
      </PrintShell>,
    );
    expect(container.querySelector('.print-watermark')?.textContent).toBe('尚未生效');
  });

  it('未传水印时不渲染', () => {
    const { container } = render(
      <PrintShell title="电子保单" documentTag="保单号 X">
        <p>正文</p>
      </PrintShell>,
    );
    expect(container.querySelector('.print-watermark')).toBeNull();
  });
});
