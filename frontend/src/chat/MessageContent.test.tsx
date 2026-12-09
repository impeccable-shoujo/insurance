import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { ChatMessage } from '../types';
import { MessageContent } from './MessageContent';

afterEach(cleanup);

const noop = vi.fn();

function renderMessage(message: ChatMessage) {
  return render(
    <MessageContent
      message={message}
      onApplyProduct={noop}
      planItemStatuses={{}}
      onSourceClick={noop}
    />,
  );
}

describe('MessageContent 合规提示与免责小字', () => {
  it('AI 回答末尾渲染固定免责小字', () => {
    renderMessage({ role: 'assistant', content: '等待期 180 天。' });

    expect(screen.getByText(/以上内容为 AI 生成的参考信息/)).toBeDefined();
  });

  it('用户消息不渲染免责小字', () => {
    renderMessage({ role: 'user', content: '等待期多久？' });

    expect(screen.queryByText(/以上内容为 AI 生成的参考信息/)).toBeNull();
  });

  it('命中合规词表时渲染黄色警告条', () => {
    renderMessage({ role: 'assistant', content: '稳赚不赔。', complianceRules: ['承诺收益'] });

    expect(screen.getByText('本回答可能包含夸大表述')).toBeDefined();
    expect(screen.getByText(/命中合规词表：承诺收益/)).toBeDefined();
  });

  it('未命中时无警告条', () => {
    renderMessage({ role: 'assistant', content: '等待期 180 天。' });

    expect(screen.queryByText('本回答可能包含夸大表述')).toBeNull();
  });
});
