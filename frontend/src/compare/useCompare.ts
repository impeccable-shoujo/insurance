import { useCallback, useEffect, useMemo, useState } from 'react';

import type { Product } from '../types';

export const COMPARE_STORAGE_KEY = 'hm-compare-ids';
export const COMPARE_LIMIT = 3;

export type ToggleResult = 'added' | 'removed' | 'limit';

export function loadCompareIds(storage: Storage | undefined = typeof window === 'undefined' ? undefined : window.localStorage): number[] {
  if (!storage) return [];
  try {
    const raw = storage.getItem(COMPARE_STORAGE_KEY);
    if (!raw) return [];
    const parsed: unknown = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed
      .filter((item): item is number => typeof item === 'number' && Number.isFinite(item))
      .map((item) => Math.trunc(item))
      .filter((item) => item > 0);
  } catch {
    return [];
  }
}

export function saveCompareIds(ids: number[], storage: Storage | undefined = typeof window === 'undefined' ? undefined : window.localStorage) {
  if (!storage) return;
  storage.setItem(COMPARE_STORAGE_KEY, JSON.stringify(ids));
}

/**
 * 产品对比状态。
 *
 * - localStorage 只存 ID 数组；加载时与接口返回的产品求交集，
 *   下架产品自动从对比中剔除，不展示陈旧信息；
 * - 上限 3 款，toggle 超限时返回 'limit'，由调用方提示。
 */
export function useCompare(products: Product[]) {
  const [ids, setIds] = useState<number[]>(loadCompareIds);

  useEffect(() => {
    saveCompareIds(ids);
  }, [ids]);

  const selected = useMemo(
    () => products.filter((product) => ids.includes(product.id)),
    [products, ids],
  );

  // 不用函数式 updater 做判断：React 18 下 updater 执行时机不保证同步，
  // 副作用（返回 'limit'/'removed'）会拿到过期结果；基于当前 state 直接计算。
  const toggle = useCallback(
    (product: Product): ToggleResult => {
      if (ids.includes(product.id)) {
        setIds(ids.filter((id) => id !== product.id));
        return 'removed';
      }
      if (ids.length >= COMPARE_LIMIT) {
        return 'limit';
      }
      setIds([...ids, product.id]);
      return 'added';
    },
    [ids],
  );

  const clear = useCallback(() => setIds([]), []);

  return { ids, selected, toggle, clear };
}
