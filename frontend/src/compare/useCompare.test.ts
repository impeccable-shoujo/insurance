import { act, renderHook } from '@testing-library/react';
import { afterEach, describe, expect, it } from 'vitest';

import type { Product } from '../types';
import {
  COMPARE_LIMIT,
  COMPARE_STORAGE_KEY,
  loadCompareIds,
  useCompare,
} from './useCompare';

afterEach(() => {
  window.localStorage.clear();
});

function makeProduct(id: number, name = `产品${id}`): Product {
  return {
    id,
    name,
    clause_name: `${name}条款.pdf`,
    category: 'medical',
    insurer: '测试保险',
    description: `${name}简介`,
    min_premium: 100,
    max_premium: 500,
    target_group: '30天-60周岁',
    highlights: ['亮点一'],
    status: 'active',
    created_at: '',
    updated_at: '',
  } as unknown as Product;
}

describe('loadCompareIds', () => {
  it('读取并清洗 localStorage 中的 ID 数组', () => {
    window.localStorage.setItem(COMPARE_STORAGE_KEY, JSON.stringify([1, 2, 'x', 0, -3]));
    expect(loadCompareIds()).toEqual([1, 2]);
  });

  it('缺失或损坏数据返回空数组', () => {
    expect(loadCompareIds()).toEqual([]);
    window.localStorage.setItem(COMPARE_STORAGE_KEY, '{broken');
    expect(loadCompareIds()).toEqual([]);
    window.localStorage.setItem(COMPARE_STORAGE_KEY, JSON.stringify({ id: 1 }));
    expect(loadCompareIds()).toEqual([]);
  });
});

describe('useCompare', () => {
  it('toggle 增删产品并持久化', () => {
    const { result } = renderHook(() => useCompare([]));

    act(() => expect(result.current.toggle(makeProduct(1))).toBe('added'));
    expect(result.current.ids).toEqual([1]);
    expect(JSON.parse(window.localStorage.getItem(COMPARE_STORAGE_KEY) ?? '')).toEqual([1]);

    act(() => expect(result.current.toggle(makeProduct(1))).toBe('removed'));
    expect(result.current.ids).toEqual([]);
  });

  it('超过上限时拒绝并保持不变', () => {
    const { result } = renderHook(() => useCompare([]));
    for (const id of [1, 2, 3]) {
      act(() => result.current.toggle(makeProduct(id)));
    }

    act(() => expect(result.current.toggle(makeProduct(4))).toBe('limit'));
    expect(result.current.ids).toHaveLength(COMPARE_LIMIT);
    expect(result.current.ids).not.toContain(4);
  });

  it('selected 与产品列表求交集：下架产品自动剔除', () => {
    window.localStorage.setItem(COMPARE_STORAGE_KEY, JSON.stringify([1, 9]));
    const { result, rerender } = renderHook(({ list }: { list: Product[] }) => useCompare(list), {
      initialProps: { list: [makeProduct(1), makeProduct(9)] },
    });

    expect(result.current.selected.map((p) => p.id)).toEqual([1, 9]);

    rerender({ list: [makeProduct(1)] });
    expect(result.current.selected.map((p) => p.id)).toEqual([1]);
  });

  it('clear 清空并持久化', () => {
    const { result } = renderHook(() => useCompare([]));
    act(() => result.current.toggle(makeProduct(1)));

    act(() => result.current.clear());
    expect(result.current.ids).toEqual([]);
    expect(window.localStorage.getItem(COMPARE_STORAGE_KEY)).toBe('[]');
  });

  it('初始时从 localStorage 恢复', () => {
    window.localStorage.setItem(COMPARE_STORAGE_KEY, JSON.stringify([1]));
    const { result } = renderHook(() => useCompare([makeProduct(1)]));
    expect(result.current.ids).toEqual([1]);
    expect(result.current.selected).toHaveLength(1);
  });
});
