import {
  CheckCircleOutlined,
  FilePdfOutlined,
  SafetyCertificateOutlined,
  StopOutlined,
} from '@ant-design/icons';
import { Button } from 'antd';

import { formatCategoryLabel } from '../categoryLabels';
import { PlanPrintView } from '../print/PlanPrintView';
import { usePrint } from '../print/usePrint';
import type { PlanInterrupt } from '../types';
import { ProductStatusAction } from './product';
import {
  extractPlanItems,
  planIdOf,
  productIdOf,
  productPlanStatus,
  textOf,
  type ApplyProductTarget,
  type ProductPlanStatus,
} from './shared';

interface PlanInterruptCardProps {
  interrupt: PlanInterrupt;
  loading: boolean;
  onApprove: () => void;
  onReject: () => void;
  onApplyProduct: (target: ApplyProductTarget) => void;
  planItemStatuses: Record<string, ProductPlanStatus>;
}

export function PlanInterruptCard({
  interrupt,
  loading,
  onApprove,
  onReject,
  onApplyProduct,
  planItemStatuses,
}: PlanInterruptCardProps) {
  const items = extractPlanItems(interrupt.plan);
  const planId = planIdOf(interrupt.plan);
  const { print, printNode } = usePrint();
  const planName = textOf(
    (interrupt.plan as Record<string, unknown> | null)?.name ??
      (interrupt.plan as Record<string, unknown> | null)?.plan_name,
  );
  const printPlan = () =>
    print(<PlanPrintView plan={interrupt.plan} />, `${planName || '保险方案'}-${Date.now()}`);
  return (
    <div className="plan-interrupt">
      {printNode}
      <div className="plan-interrupt__header">
        <div>
          <span>方案确认</span>
          <h3>{interrupt.confirm_info}</h3>
        </div>
        <SafetyCertificateOutlined />
      </div>
      <PlanSummary plan={interrupt.plan} itemCount={items.length} />
      {items.length ? (
        <div className="plan-items">
          {items.map((item, index) => {
            const status = productPlanStatus(item.status);
            const productId = productIdOf(item);
            const itemPlanId = textOf(item.plan_id).trim() || planId;
            const itemId = textOf(item.id).trim() || null;
            const displayStatus = itemId ? planItemStatuses[itemId] ?? status : status;
            return (
              <div className="plan-item" key={textOf(item.id ?? item.product_id ?? index)}>
                <div className="plan-item__top">
                  <strong>{textOf(item.name ?? item.product_name ?? `产品 ${index + 1}`)}</strong>
                  <span>{formatCategoryLabel(item.category ?? item.insurance_category)}</span>
                </div>
                {item.annual_premium_budget ? (
                  <small>预算参考：¥{textOf(item.annual_premium_budget)} / 年</small>
                ) : null}
                {item.recommendation_reason || item.reason ? (
                  <p>{textOf(item.recommendation_reason ?? item.reason)}</p>
                ) : null}
                {displayStatus ? (
                  <ProductStatusAction
                    productId={productId}
                    planId={itemPlanId}
                    itemId={itemId}
                    status={displayStatus}
                    onApplyProduct={onApplyProduct}
                  />
                ) : null}
              </div>
            );
          })}
        </div>
      ) : (
        <pre>{JSON.stringify(interrupt.plan, null, 2)}</pre>
      )}
      <div className="plan-actions">
        <Button
          icon={<FilePdfOutlined />}
          disabled={items.length === 0}
          onClick={printPlan}
        >
          导出方案书
        </Button>
        <Button
          type="primary"
          icon={<CheckCircleOutlined />}
          loading={loading}
          disabled={!interrupt.action.includes('approve')}
          onClick={onApprove}
        >
          确认保存方案
        </Button>
        <Button
          danger
          icon={<StopOutlined />}
          disabled={loading || !interrupt.action.includes('reject')}
          onClick={onReject}
        >
          继续调整
        </Button>
      </div>
    </div>
  );
}

function PlanSummary({ plan, itemCount }: { plan: unknown; itemCount: number }) {
  if (!plan || typeof plan !== 'object') return null;
  const record = plan as Record<string, unknown>;
  const name = record.name ?? record.plan_name ?? record.title;
  const summary = record.summary ?? record.budget_note ?? record.recommendation_reason;
  const budget = record.annual_premium_budget;
  if (!name && !summary && !budget && itemCount === 0) return null;
  return (
    <div className="plan-summary">
      <div>
        {name ? <strong>{textOf(name)}</strong> : null}
        {summary ? <p>{textOf(summary)}</p> : null}
      </div>
      <dl>
        <div>
          <dt>产品数</dt>
          <dd>{itemCount}</dd>
        </div>
        {budget ? (
          <div>
            <dt>预算参考</dt>
            <dd>¥{textOf(budget)} / 年</dd>
          </div>
        ) : null}
      </dl>
    </div>
  );
}
