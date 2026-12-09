import { useCallback, useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { createPortal } from 'react-dom';

import { PRINT_ROOT_ID } from './printShared';
import './print.css';

/**
 * `window.print()` 导出 PDF 的最小工具。
 *
 * 用法：`print(<PlanPrintView plan={...} />, '我的方案-20261209')`；
 * 返回的 printNode 必须渲染进组件树（portal 挂到 body）。
 *
 * 机制：把打印视图挂到 body（屏显隐藏），临时改 document.title
 * （浏览器"另存为 PDF"默认以此命名），触发打印，`afterprint` 事件里还原。
 * 打印对话框依赖用户手动"另存为 PDF"，以 Chrome/Edge 为准。
 */
export function usePrint() {
  const [content, setContent] = useState<ReactNode | null>(null);
  const titleBackupRef = useRef('');

  const print = useCallback((node: ReactNode, title: string) => {
    titleBackupRef.current = document.title;
    document.title = title;
    setContent(node);
  }, []);

  useEffect(() => {
    if (!content) return;
    const restore = () => {
      document.title = titleBackupRef.current;
      setContent(null);
    };
    window.addEventListener('afterprint', restore, { once: true });
    // 等打印视图完成挂载与字体渲染再弹打印对话框
    const timer = window.setTimeout(() => window.print(), 150);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener('afterprint', restore);
    };
  }, [content]);

  const printNode =
    content !== null
      ? createPortal(
          <div id={PRINT_ROOT_ID} className="print-view">
            {content}
          </div>,
          document.body,
        )
      : null;

  return { print, printNode };
}
