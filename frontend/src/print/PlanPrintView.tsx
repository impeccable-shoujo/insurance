import type { ReactNode } from 'react';

import { formatCategoryLabel } from '../categoryLabels';
import { extractPlanItems, textOf } from '../chat/shared';
import { formatMoneyValue, printDate, PRINT_DISCLAIMER } from './printShared';

/**
 * 保险方案书打印视图：A4 版式，数据直接来自 interrupt.plan（不新增后端接口）。
 * 产品项按 priority 升序；字段缺失时缺省占位，不阻塞导出。
 */
export function PlanPrintView({ plan }: { plan: unknown }) {
  const record = (plan && typeof plan === 'object' ? plan : {}) as Record<string, unknown>;
  const planName = textOf(record.name ?? record.plan_name ?? record.title) || '保险保障方案';
  const summary = textOf(record.summary ?? record.budget_note ?? record.recommendation_reason);
  const budget = record.annual_premium_budget;
  const profile = (record.insured_profile && typeof record.insured_profile === 'object'
    ? record.insured_profile
    : {}) as Record<string, unknown>;
  const items = extractPlanItems(plan)
    .map((item, index) => ({ item, index }))
    .sort((left, right) => {
      const lp = Number(left.item.priority);
      const rp = Number(right.item.priority);
      const lv = Number.isFinite(lp) ? lp : Number.MAX_SAFE_INTEGER;
      const rv = Number.isFinite(rp) ? rp : Number.MAX_SAFE_INTEGER;
      return lv - rv || left.index - right.index;
    });

  return (
    <PrintShell title="保险方案书" documentTag={`${planName} · 生成日期 ${printDate()}`}>
      <h1>安心保 · {planName}</h1>
      <p className="print-meta">生成日期：{printDate()}</p>
      {summary ? <p>{summary}</p> : null}
      {budget ? <dl><dt>预算参考</dt><dd>¥{formatMoneyValue(budget)} / 年</dd></dl> : null}

      {Object.keys(profile).length ? (
        <>
          <h2>被保人画像</h2>
          <dl>
            {Object.entries(profile).map(([key, value]) => (
              <div key={key} className="print-profile-row">
                <dt>{key}</dt>
                <dd>{textOf(value)}</dd>
              </div>
            ))}
          </dl>
        </>
      ) : null}

      <h2>推荐产品组合（{items.length} 项）</h2>
      {items.length ? (
        <table>
          <thead>
            <tr>
              <th style={{ width: '8mm' }}>#</th>
              <th style={{ width: '34mm' }}>产品</th>
              <th style={{ width: '22mm' }}>类型</th>
              <th style={{ width: '24mm' }}>预算参考</th>
              <th>推荐理由</th>
            </tr>
          </thead>
          <tbody>
            {items.map(({ item, index }) => (
              <tr key={textOf(item.id) || index}>
                <td>{index + 1}</td>
                <td>{textOf(item.name ?? item.product_name) || `产品 ${index + 1}`}</td>
                <td>{formatCategoryLabel(item.category ?? item.insurance_category)}</td>
                <td>
                  {item.annual_premium_budget
                    ? `¥${formatMoneyValue(item.annual_premium_budget)} / 年`
                    : '—'}
                </td>
                <td>{textOf(item.recommendation_reason ?? item.reason) || '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <p>方案暂未包含产品项。</p>
      )}
    </PrintShell>
  );
}

/** 打印页公共骨架：标题条 + 正文 + 每页底部免责声明。 */
export function PrintShell({
  title,
  documentTag,
  watermark,
  children,
}: {
  title: string;
  documentTag: string;
  watermark?: string | null;
  children: ReactNode;
}) {
  return (
    <section aria-label={title}>
      {watermark ? <div className="print-watermark">{watermark}</div> : null}
      {children}
      <footer className="print-footer">
        {documentTag} —— {PRINT_DISCLAIMER}
      </footer>
    </section>
  );
}
