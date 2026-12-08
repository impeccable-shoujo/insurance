import { describe, expect, it } from 'vitest';

import { ApiError } from '../api';
import type { AdditionalInfo, ChatMessage, PlanInterrupt } from '../types';
import {
  collectPlanIds,
  extractPlanItems,
  formatThreadTime,
  isUnauthorized,
  mergePlanItemStatuses,
  normalizeHistoryMessages,
  productPlanStatus,
  textOf,
} from './shared';

const clauseSources: AdditionalInfo = {
  type: 'clause_sources',
  sources: [{ source_id: 'ref-001', clause_name: 'a.pdf' }],
};

function message(role: ChatMessage['role'], content: string, additionalInfo?: AdditionalInfo[]): ChatMessage {
  return { role, content, additionalInfo };
}

describe('extractPlanItems', () => {
  it('依次尝试 items / plan_items / products', () => {
    expect(extractPlanItems({ items: [{ id: 'a' }] })).toHaveLength(1);
    expect(extractPlanItems({ plan_items: [{ id: 'a' }, { id: 'b' }] })).toHaveLength(2);
    expect(extractPlanItems({ products: [{ id: 'a' }] })).toHaveLength(1);
  });

  it('非对象或缺失时返回空数组', () => {
    expect(extractPlanItems(null)).toEqual([]);
    expect(extractPlanItems({ items: 'nope' })).toEqual([]);
    expect(extractPlanItems({})).toEqual([]);
  });
});

describe('mergePlanItemStatuses', () => {
  it('按 item.id 汇总状态，忽略未知状态', () => {
    const statuses = mergePlanItemStatuses([
      { items: [{ id: 'i1', status: 'insured' }, { id: 'i2', status: 'unknown' }] },
      { items: [{ id: 'i3', status: 'APPLYING' }] },
    ]);

    expect(statuses).toEqual({ i1: 'insured', i3: 'applying' });
  });
});

describe('collectPlanIds', () => {
  it('从引用里的产品与 interrupt 方案收集 plan_id 并去重排序', () => {
    const messages = [
      message('assistant', '答', [
        { type: 'products', title: '候选产品', products: [{ plan_id: 'p2' }, { plan_id: 'p1' }] },
      ]),
      message('assistant', '答', [
        { type: 'products', title: '候选产品', products: [{ plan_id: 'p1' }] },
      ]),
    ];
    const interrupt: PlanInterrupt = {
      plan: { id: 'p3', items: [{ plan_id: 'p4' }] },
      confirm_info: '是否保存',
      action: ['approve', 'reject'],
    };

    expect(collectPlanIds(messages, interrupt)).toEqual(['p1', 'p2', 'p3', 'p4']);
  });

  it('没有方案引用时返回空数组', () => {
    expect(collectPlanIds([message('assistant', '答', [clauseSources])], null)).toEqual([]);
  });
});

describe('normalizeHistoryMessages', () => {
  it('把 additional_info 规范化成 additionalInfo', () => {
    const result = normalizeHistoryMessages([
      {
        role: 'assistant',
        content: '答',
        additional_info: { 'ref-001': { clause_name: 'a.pdf' } },
      },
    ]);

    expect(result[0].additionalInfo?.[0]).toMatchObject({ type: 'clause_sources' });
  });

  it('缺失引用时为空数组', () => {
    expect(normalizeHistoryMessages([{ role: 'user', content: '问' }])[0].additionalInfo).toEqual([]);
  });

  it('保留消息 id，供回答反馈定位；空 id 视为缺失', () => {
    const result = normalizeHistoryMessages([
      { role: 'assistant', content: '答', id: 'msg-1' },
      { role: 'assistant', content: '旧', id: '' },
      { role: 'user', content: '问' },
    ]);

    expect(result[0].id).toBe('msg-1');
    expect(result[1].id).toBeUndefined();
    expect(result[2].id).toBeUndefined();
  });
});

describe('小工具', () => {
  it('textOf 处理 null/数字/字符串', () => {
    expect(textOf(null)).toBe('');
    expect(textOf(12)).toBe('12');
    expect(textOf(' x ')).toBe(' x ');
  });

  it('productPlanStatus 只接受三个合法值', () => {
    expect(productPlanStatus('insured')).toBe('insured');
    expect(productPlanStatus(' APPLYING ')).toBe('applying');
    expect(productPlanStatus('other')).toBeNull();
  });

  it('isUnauthorized 只认 401', () => {
    expect(isUnauthorized(new ApiError('x', 401))).toBe(true);
    expect(isUnauthorized(new ApiError('x', 403))).toBe(false);
    expect(isUnauthorized(new Error('x'))).toBe(false);
  });

  it('formatThreadTime 格式化有效时间、原样返回非法值', () => {
    expect(formatThreadTime('2026-03-04T05:06:00Z')).toMatch(/^\d{2}-\d{2} \d{2}:\d{2}$/);
    expect(formatThreadTime('not-a-date')).toBe('not-a-date');
  });
});