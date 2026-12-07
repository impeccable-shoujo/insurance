import { cleanup } from '@testing-library/react';
import { afterEach, vi } from 'vitest';

// jsdom 没有实现这几项浏览器 API，antd 与页面组件都会直接调用
Element.prototype.scrollIntoView = () => {};
window.scrollTo = () => {};

if (!window.matchMedia) {
  Object.defineProperty(window, 'matchMedia', {
    writable: true,
    value: (query: string) => ({
      matches: false,
      media: query,
      onchange: null,
      addListener: () => {},
      removeListener: () => {},
      addEventListener: () => {},
      removeEventListener: () => {},
      dispatchEvent: () => false,
    }),
  });
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});