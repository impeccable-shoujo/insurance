import {
  ArrowLeftOutlined,
  FileTextOutlined,
  SafetyCertificateOutlined,
} from '@ant-design/icons';
import {
  Alert,
  Button,
  Empty,
  Form,
  Input,
  InputNumber,
  Modal,
  Select,
  Skeleton,
  Tabs,
  Tag,
} from 'antd';
import { useCallback, useEffect, useState } from 'react';

import { ApiError, listClaimPolicies, listClaims, submitClaim } from './api';
import type { AuthSession, ClaimPolicy, ClaimRecord, ClaimType } from './types';

interface ClaimPageProps {
  session: AuthSession;
  onBack: () => void;
  onSessionExpired: () => void;
}

interface ClaimFormValues {
  policyId: string;
  claimType: ClaimType;
  amount?: number | null;
  description?: string;
}

const CLAIM_TYPE_OPTIONS: Array<{ label: string; value: ClaimType }> = [
  { label: '医疗', value: 'medical' },
  { label: '意外', value: 'accident' },
  { label: '重疾', value: 'critical_illness' },
  { label: '寿险', value: 'life' },
];

const CLAIM_TYPE_LABELS: Record<string, string> = {
  medical: '医疗',
  accident: '意外',
  critical_illness: '重疾',
  life: '寿险',
};

const CLAIM_STATUS_LABELS: Record<string, string> = {
  submitted: '已提交',
  reviewing: '审核中',
  approved: '已通过',
  paid: '已赔付',
  rejected: '已拒赔',
};

const POLICY_STATUS_LABELS: Record<string, string> = {
  active: '保障中',
  pending: '待生效',
  expired: '已过期',
  terminated: '已终止',
};

function formatDate(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleDateString('zh-CN');
}

function formatAmount(value: ClaimRecord['amount']): string {
  if (value === null || value === undefined || value === '') return '未填写';
  const numeric = Number(value);
  return Number.isFinite(numeric)
    ? `¥${numeric.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
    : String(value);
}

export function ClaimPage({ session, onBack, onSessionExpired }: ClaimPageProps) {
  const [policies, setPolicies] = useState<ClaimPolicy[]>([]);
  const [claims, setClaims] = useState<ClaimRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState('policies');
  const [reportOpen, setReportOpen] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [form] = Form.useForm<ClaimFormValues>();

  const claimablePolicies = policies.filter((policy) => policy.status === 'active');

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [nextPolicies, nextClaims] = await Promise.all([listClaimPolicies(), listClaims()]);
      setPolicies(nextPolicies);
      setClaims(nextClaims);
    } catch (reason) {
      if (reason instanceof ApiError && reason.status === 401) {
        onSessionExpired();
        return;
      }
      setError(reason instanceof Error ? reason.message : '理赔信息加载失败');
    } finally {
      setLoading(false);
    }
  }, [onSessionExpired]);

  useEffect(() => {
    void load();
  }, [load]);

  function openReport(policyId?: string) {
    setSubmitError(null);
    form.setFieldsValue({
      policyId: policyId ?? claimablePolicies[0]?.id,
      claimType: undefined,
      amount: null,
      description: '',
    });
    setReportOpen(true);
  }

  async function submit(values: ClaimFormValues) {
    setSubmitting(true);
    setSubmitError(null);
    try {
      const created = await submitClaim({
        policy_id: values.policyId,
        claim_type: values.claimType,
        amount: values.amount ?? null,
        description: values.description?.trim() || undefined,
      });
      setReportOpen(false);
      setActiveTab('claims');
      setSuccessMessage(`报案成功，报案号 ${created.claim_number ?? created.id}`);
      await load();
    } catch (reason) {
      if (reason instanceof ApiError && reason.status === 401) {
        onSessionExpired();
        return;
      }
      setSubmitError(reason instanceof Error ? reason.message : '报案提交失败，请稍后重试');
    } finally {
      setSubmitting(false);
    }
  }

  const tabItems = [
    {
      key: 'policies',
      label: `可报案保单 ${claimablePolicies.length}/${policies.length}`,
      children: policies.length ? (
        <div className="claim-card-grid">
          {policies.map((policy) => {
            const claimable = policy.status === 'active';
            return (
              <div className="claim-card" key={policy.id}>
                <div className="claim-card__top">
                  <div>
                    <strong>{policy.policy_number}</strong>
                    <span>产品 ID：{policy.product_id}</span>
                  </div>
                  <Tag color={claimable ? 'success' : 'default'}>
                    {POLICY_STATUS_LABELS[policy.status] ?? policy.status}
                  </Tag>
                </div>
                <dl className="claim-card__meta">
                  <div><dt>生效日期</dt><dd>{formatDate(policy.effective_at)}</dd></div>
                  <div><dt>到期日期</dt><dd>{policy.expires_at ? formatDate(policy.expires_at) : '长期'}</dd></div>
                </dl>
                <div className="claim-card__footer">
                  <Button
                    type="primary"
                    icon={<FileTextOutlined />}
                    disabled={!claimable}
                    onClick={() => openReport(policy.id)}
                  >
                    报案
                  </Button>
                </div>
              </div>
            );
          })}
        </div>
      ) : (
        <Empty description="您名下暂无保单，完成投保后即可在此报案" />
      ),
    },
    {
      key: 'claims',
      label: `理赔记录 ${claims.length}`,
      children: claims.length ? (
        <div className="claim-card-grid">
          {claims.map((claim) => (
            <div className="claim-card" key={claim.id}>
              <div className="claim-card__top">
                <div>
                  <strong>{claim.claim_number ?? '报案号待生成'}</strong>
                  <span>{CLAIM_TYPE_LABELS[claim.claim_type] ?? claim.claim_type}理赔</span>
                </div>
                <Tag color={claim.status === 'paid' || claim.status === 'approved' ? 'success' : 'processing'}>
                  {CLAIM_STATUS_LABELS[claim.status] ?? claim.status}
                </Tag>
              </div>
              <dl className="claim-card__meta">
                <div><dt>报案金额</dt><dd>{formatAmount(claim.amount)}</dd></div>
                <div><dt>提交时间</dt><dd>{formatDate(claim.submitted_at)}</dd></div>
              </dl>
              {claim.description ? <p className="claim-card__description">{claim.description}</p> : null}
            </div>
          ))}
        </div>
      ) : (
        <Empty description="暂无理赔记录" />
      ),
    },
  ];

  return (
    <div className="claim-page">
      <header className="advisor-header">
        <div className="brand">
          <span className="brand__mark"><SafetyCertificateOutlined /></span>
          <span><strong>安心保</strong><small>理赔服务</small></span>
        </div>
        <div>
          <span>{session.user.displayName || session.user.username}</span>
          <Button icon={<ArrowLeftOutlined />} onClick={onBack}>返回商城</Button>
        </div>
      </header>

      <main className="claim-shell">
        <section className="claim-header">
          <div>
            <span>在线报案</span>
            <h1>理赔服务</h1>
            <p>查看本人名下保单并发起报案，提交后可在理赔记录中查看进度。</p>
          </div>
          <Button type="primary" icon={<FileTextOutlined />} disabled={!claimablePolicies.length} onClick={() => openReport()}>
            {claimablePolicies.length ? '发起报案' : '暂无可报案保单'}
          </Button>
        </section>

        {successMessage ? (
          <Alert
            className="claim-alert"
            type="success"
            showIcon
            closable
            message={successMessage}
            onClose={() => setSuccessMessage(null)}
          />
        ) : null}
        {error ? (
          <Alert
            className="claim-alert"
            type="error"
            showIcon
            message="理赔信息加载失败"
            description={error}
            action={<Button onClick={() => void load()}>重新加载</Button>}
          />
        ) : null}

        <section className="claim-content">
          {loading ? (
            <div className="claim-skeleton"><Skeleton active paragraph={{ rows: 6 }} /></div>
          ) : (
            <Tabs activeKey={activeTab} onChange={setActiveTab} items={tabItems} />
          )}
        </section>
      </main>

      <Modal
        open={reportOpen}
        title="发起理赔报案"
        okText="提交报案"
        cancelText="取消"
        confirmLoading={submitting}
        destroyOnClose
        onCancel={() => {
          if (!submitting) setReportOpen(false);
        }}
        onOk={() => void form.submit()}
      >
        <Form form={form} layout="vertical" requiredMark={false} onFinish={(values) => void submit(values)}>
          {submitError ? <Alert className="claim-form-alert" type="error" showIcon message={submitError} /> : null}
          <Form.Item
            name="policyId"
            label="报案保单"
            rules={[{ required: true, message: '请选择保单' }]}
          >
            <Select
              placeholder="选择保障中的保单"
              options={claimablePolicies.map((policy) => ({
                label: `${policy.policy_number}（产品 ID：${policy.product_id}）`,
                value: policy.id,
              }))}
            />
          </Form.Item>
          <Form.Item
            name="claimType"
            label="理赔类型"
            rules={[{ required: true, message: '请选择理赔类型' }]}
          >
            <Select placeholder="请选择理赔类型" options={CLAIM_TYPE_OPTIONS} />
          </Form.Item>
          <Form.Item name="amount" label="报案金额" rules={[{ type: 'number', min: 0, message: '金额不能为负数' }]}>
            <InputNumber min={0} precision={2} placeholder="选填" style={{ width: '100%' }} prefix="¥" />
          </Form.Item>
          <Form.Item name="description" label="情况说明" rules={[{ max: 1000, message: '说明不能超过 1000 字' }]}>
            <Input.TextArea rows={4} maxLength={1000} showCount placeholder="简要描述出险情况（选填）" />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
