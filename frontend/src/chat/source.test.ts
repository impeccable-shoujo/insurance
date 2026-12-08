import { describe, expect, it } from 'vitest';

import type { ClauseSource } from '../types';
import { pageRangeLabel, sourceReferenceLabel } from './source';

function source(overrides: Partial<ClauseSource>): ClauseSource {
  return { source_id: 'ref-001', clause_name: '星辰守护条款.pdf', ...overrides };
}

describe('sourceReferenceLabel', () => {
  it('有注册号与页码时都拼接', () => {
    const label = sourceReferenceLabel(
      source({ clause_no: 'C000001', page_start: 3, page_end: 5 }),
    );
    expect(label).toBe('星辰守护条款.pdf 注册号：C000001（第 3–5 页）');
  });

  it('单页时不显示区间', () => {
    expect(pageRangeLabel(source({ page_start: 7, page_end: 7 }))).toBe('（第 7 页）');
  });

  it('缺页码或非法区间时缺省', () => {
    expect(pageRangeLabel(source({}))).toBe('');
    expect(pageRangeLabel(source({ page_start: 5, page_end: 2 }))).toBe('');
    expect(sourceReferenceLabel(source({}))).toBe('星辰守护条款.pdf');
  });
});
