import { describe, expect, it } from 'vitest';

import { attachInfoToLastAssistantMessage, normalizeAdditionalInfo } from './additionalInfo';
import type { AdditionalInfo } from './types';

interface Message {
  role: string;
  content: string;
  additionalInfo?: AdditionalInfo[];
}

describe('normalizeAdditionalInfo', () => {
  it('空值返回空数组', () => {
    expect(normalizeAdditionalInfo(null)).toEqual([]);
    expect(normalizeAdditionalInfo(undefined)).toEqual([]);
    expect(normalizeAdditionalInfo('text')).toEqual([]);
  });

  it('把后端 {ref-001: {...}} 字典转成 clause_sources', () => {
    const result = normalizeAdditionalInfo({
      'ref-001': { clause_name: 'a.pdf', section_path: ['一', '二'], content: '正文' },
    });

    expect(result).toEqual([
      {
        type: 'clause_sources',
        sources: [
          {
            clause_name: 'a.pdf',
            section_path: ['一', '二'],
            content: '正文',
            source_id: 'ref-001',
          },
        ],
      },
    ]);
  });

  it('支持 clause_sources / sources 包装', () => {
    const result = normalizeAdditionalInfo({
      sources: [{ source_id: 'ref-002', clause_name: 'b.pdf' }],
    });

    expect(result).toHaveLength(1);
    expect(result[0]).toMatchObject({ type: 'clause_sources' });
    expect(result[0].type === 'clause_sources' && result[0].sources[0].source_id).toBe('ref-002');
  });

  it('数组按产品处理，product_id 决定标题', () => {
    const result = normalizeAdditionalInfo([{ product_id: 6, name: '百万医疗' }]);

    expect(result).toEqual([
      {
        type: 'products',
        title: '推荐方案产品',
        products: [{ product_id: 6, name: '百万医疗' }],
      },
    ]);
  });

  it('plan_items 包装按推荐方案产品处理', () => {
    const result = normalizeAdditionalInfo({ plan_items: [{ product_id: 1 }] });

    expect(result[0]).toMatchObject({ type: 'products', title: '推荐方案产品' });
  });

  it('识别保单对象', () => {
    const result = normalizeAdditionalInfo({ policy_number: 'POL-1', effective_at: '2026-01-01' });

    expect(result[0]).toMatchObject({ type: 'policies', title: '保单信息' });
    expect(result[0].type === 'policies' && result[0].policies[0].policy_number).toBe('POL-1');
  });

  it('丢弃没有 source_id 的条目', () => {
    expect(normalizeAdditionalInfo({ a: null, b: 1 })).toEqual([]);
  });
});

describe('attachInfoToLastAssistantMessage', () => {
  it('追加到最后一条 assistant 消息', () => {
    const messages: Message[] = [
      { role: 'user', content: '问' },
      { role: 'assistant', content: '答' },
      { role: 'user', content: '再问' },
    ];
    const info: AdditionalInfo[] = [{ type: 'clause_sources', sources: [] }];

    const result = attachInfoToLastAssistantMessage(messages, info);

    expect(result[1].additionalInfo).toEqual(info);
    expect(result[0].additionalInfo).toBeUndefined();
  });

  it('合并到已有引用之后', () => {
    const messages: Message[] = [
      {
        role: 'assistant',
        content: '答',
        additionalInfo: [{ type: 'products', title: '候选产品', products: [] }],
      },
    ];
    const info: AdditionalInfo[] = [{ type: 'clause_sources', sources: [] }];

    const result = attachInfoToLastAssistantMessage(messages, info);

    expect(result[0].additionalInfo).toHaveLength(2);
  });

  it('空引用不改动数组', () => {
    const messages: Message[] = [{ role: 'assistant', content: '答' }];

    expect(attachInfoToLastAssistantMessage(messages, [])).toBe(messages);
  });

  it('没有 assistant 消息时原样返回', () => {
    const messages: Message[] = [{ role: 'user', content: '问' }];
    const info: AdditionalInfo[] = [{ type: 'clause_sources', sources: [] }];

    expect(attachInfoToLastAssistantMessage(messages, info)).toBe(messages);
  });
});