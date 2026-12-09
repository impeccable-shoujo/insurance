import { formatCategoryLabel } from '../categoryLabels';
import { textOf } from '../chat/shared';
import type { AdditionalPolicy } from '../types';
import { formatMoneyValue, printDate } from './printShared';
import { PrintShell } from './PlanPrintView';

function coverageAmount(policy: AdditionalPolicy): unknown {
  return (
    policy.coverage_amount ??
    policy.coverage_snapshot?.coverage_amount ??
    policy.coverage_snapshot?.annual_limit
  );
}

function periodText(policy: AdditionalPolicy): string {
  const start = textOf(policy.effective_at).slice(0, 10);
  const end = textOf(policy.expires_at).slice(0, 10);
  if (start && end) return `${start} 至 ${end}`;
  return start || end || '未提供';
}

/** 待生效/已失效保单的水印文字，避免截图被误当成有效凭证。 */
export function policyWatermark(status: unknown): string | null {
  switch (textOf(status).trim().toLowerCase()) {
    case 'pending':
      return '尚未生效';
    case 'expired':
    case 'terminated':
      return '已失效';
    default:
      return null;
  }
}

/**
 * 电子保单（参考版）打印视图：数据来自保单卡片的 AdditionalPolicy。
 * 字段在库里为空时显示"未填写"占位（设计文档 §6.3④ 的既定取舍）。
 */
export function PolicyPrintView({ policy }: { policy: AdditionalPolicy }) {
  const productName = textOf(policy.product?.name ?? policy.policy_snapshot?.product_name) || '未填写';
  const category = textOf(policy.product?.category ?? policy.policy_snapshot?.category);
  const coverage = coverageAmount(policy);
  const watermark = policyWatermark(policy.status);

  return (
    <PrintShell
      title="电子保单（参考版）"
      documentTag={`保单号 ${textOf(policy.policy_number) || '—'} · 生成日期 ${printDate()}`}
      watermark={watermark}
    >
      <h1>安心保 · 电子保单（参考版）</h1>
      <p className="print-meta">生成日期：{printDate()}</p>
      <dl>
        <dt>保单号</dt>
        <dd>{textOf(policy.policy_number) || '未填写'}</dd>
        <dt>状态</dt>
        <dd>{statusText(policy.status)}</dd>
        <dt>产品名称</dt>
        <dd>{productName}</dd>
        {category ? (
          <>
            <dt>险种</dt>
            <dd>{formatCategoryLabel(category)}</dd>
          </>
        ) : null}
        <dt>被保人</dt>
        <dd>{textOf(policy.insured_name) || '未填写'}</dd>
        {policy.insured_phone ? (
          <>
            <dt>联系电话</dt>
            <dd>{textOf(policy.insured_phone)}</dd>
          </>
        ) : null}
        <dt>保障期间</dt>
        <dd>{periodText(policy)}</dd>
        {coverage ? (
          <>
            <dt>保额 / 限额</dt>
            <dd>¥{formatMoneyValue(coverage)}</dd>
          </>
        ) : null}
        {policy.premium_amount ? (
          <>
            <dt>保费</dt>
            <dd>¥{formatMoneyValue(policy.premium_amount)} / 年</dd>
          </>
        ) : null}
      </dl>
    </PrintShell>
  );
}

function statusText(value: unknown): string {
  switch (textOf(value).trim().toLowerCase()) {
    case 'active':
      return '生效中';
    case 'pending':
      return '待生效';
    case 'expired':
      return '已失效';
    case 'terminated':
      return '已终止';
    default:
      return textOf(value) || '未知';
  }
}
