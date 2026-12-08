import { render, screen, waitFor } from '@testing-library/react';
import type { ReactElement } from 'react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { AppRoutes } from './App';
import type { BackendUser } from './types';

const demoUser: BackendUser = {
  id: 1,
  username: 'demo',
  email: 'demo@example.com',
  display_name: '演示用户',
};

const apiMock = vi.hoisted(() => ({
  getCurrentUser: vi.fn(),
  logout: vi.fn(),
  listProducts: vi.fn(),
  listChatThreads: vi.fn(),
  createChatThread: vi.fn(),
  getChatHistory: vi.fn(),
  getInsurancePlan: vi.fn(),
  listClaimPolicies: vi.fn(),
  listClaims: vi.fn(),
}));

vi.mock('./api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('./api')>();
  return { ...actual, ...apiMock };
});

function renderAt(path: string): ReactElement {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AppRoutes />
    </MemoryRouter>,
  ) as unknown as ReactElement;
}

describe('路由与鉴权编排', () => {
  beforeEach(() => {
    apiMock.getCurrentUser.mockReset();
    apiMock.listProducts.mockResolvedValue([]);
    apiMock.logout.mockResolvedValue(undefined);
  });

  it('首页展示商城标题', async () => {
    apiMock.getCurrentUser.mockRejectedValue(new Error('unauthorized'));

    renderAt('/');

    expect(await screen.findByText('选对保障，更从容地面对生活')).toBeDefined();
    expect(document.title).toBe('安心保 · 保险智能商城');
  });

  it('未登录访问 /advisor 时回落到首页并弹出登录框', async () => {
    apiMock.getCurrentUser.mockRejectedValue(new Error('unauthorized'));

    renderAt('/advisor');

    expect(await screen.findByText('欢迎来到安心保')).toBeDefined();
    expect(screen.getByText('选对保障，更从容地面对生活')).toBeDefined();
  });

  it('未登录访问 /claims 时登录框同时带上理赔意图', async () => {
    apiMock.getCurrentUser.mockRejectedValue(new Error('unauthorized'));

    renderAt('/claims');

    expect(await screen.findByText('欢迎来到安心保')).toBeDefined();
    // 仍然停留在 /claims 路由上（登录后会自动跳转回理赔页），标题按路由而非按落地页
    expect(document.title).toBe('理赔服务 · 安心保');
  });

  it('未知路径渲染 404 页并给出返回入口', async () => {
    apiMock.getCurrentUser.mockRejectedValue(new Error('unauthorized'));

    renderAt('/no-such-page');

    expect(await screen.findByText('页面不存在')).toBeDefined();
    expect(screen.getByRole('link', { name: /返回商城首页/ })).toBeDefined();
  });

  it('已登录访问 /advisor 渲染顾问页，并把标题切换过去', async () => {
    apiMock.getCurrentUser.mockResolvedValue(demoUser);
    apiMock.listChatThreads.mockResolvedValue([
      {
        id: 'thread-1',
        title: '保险咨询',
        created_at: new Date().toISOString(),
        updated_at: new Date().toISOString(),
      },
    ]);
    apiMock.getChatHistory.mockResolvedValue({
      thread_id: 'thread-1',
      messages: [],
      interrupt: null,
    });

    renderAt('/advisor');

    // AdvisorPage 是 lazy chunk：冷启动（首次转译 antd 依赖图）可能远超默认 1s，
    // 这里放宽到 15s，只验证"最终渲染出顾问页"，不断言导入耗时
    expect(await screen.findByText('智能顾问', {}, { timeout: 15000 })).toBeDefined();
    await waitFor(() => expect(document.title).toBe('智能顾问 · 安心保'), { timeout: 15000 });
    expect(screen.queryByText('欢迎来到安心保')).toBeNull();
  });
});