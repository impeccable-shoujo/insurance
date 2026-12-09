import { act, cleanup, render } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { usePrint } from './usePrint';

beforeEach(() => {
  document.title = '安心保';
  vi.stubGlobal('print', vi.fn());
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  document.title = '安心保';
});

/** 消费 usePrint 的测试挂载件：printNode 随 hook 状态重新渲染。 */
function PrintHarness({
  onReady,
}: {
  onReady: (print: (node: React.ReactNode, title: string) => void) => void;
}) {
  const { print, printNode } = usePrint();
  onReady(print);
  return <>{printNode}</>;
}

describe('usePrint', () => {
  it('print 后临时替换 document.title 并挂载打印视图', () => {
    let trigger: ((node: React.ReactNode, title: string) => void) | undefined;
    render(<PrintHarness onReady={(fn) => (trigger = fn)} />);

    act(() => trigger?.(<div>打印内容</div>, '我的方案-20261209'));

    expect(document.title).toBe('我的方案-20261209');
    const view = document.querySelector('.print-view');
    expect(view).not.toBeNull();
    expect(view?.textContent).toContain('打印内容');
  });

  it('afterprint 事件后还原标题并卸载打印视图', () => {
    let trigger: ((node: React.ReactNode, title: string) => void) | undefined;
    render(<PrintHarness onReady={(fn) => (trigger = fn)} />);

    act(() => trigger?.(<div>打印内容</div>, '文件名'));
    act(() => {
      window.dispatchEvent(new Event('afterprint'));
    });

    expect(document.title).toBe('安心保');
    expect(document.querySelector('.print-view')).toBeNull();
  });

  it('打印视图渲染在 body 下，触发 window.print', async () => {
    let trigger: ((node: React.ReactNode, title: string) => void) | undefined;
    render(<PrintHarness onReady={(fn) => (trigger = fn)} />);

    act(() => trigger?.(<div>内容</div>, '文件名'));
    const view = document.querySelector('.print-view');
    expect(view).not.toBeNull();
    expect(view?.parentElement).toBe(document.body);

    // usePrint 在 150ms 后调用 window.print；用真实定时器避免 fake/real 混用的时序干扰
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 220));
    });
    expect(window.print).toHaveBeenCalled();
  });
});
