import { beforeEach, describe, expect, it, vi } from 'vitest';

import { ApiError, login, streamChat } from './api';

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

function sseResponse(chunks: string[]): Response {
  const encoder = new TextEncoder();
  const stream = new ReadableStream<Uint8Array>({
    start(controller) {
      chunks.forEach((chunk) => controller.enqueue(encoder.encode(chunk)));
      controller.close();
    },
  });
  return new Response(stream, {
    status: 200,
    headers: { 'Content-Type': 'text/event-stream' },
  });
}

describe('request 错误文案', () => {
  it('优先使用业务错误的 message 字段', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse({ code: 'X', message: '账号或密码错误' }, 401)));

    await expect(login({ account: 'demo', password: 'x' })).rejects.toMatchObject({
      message: '账号或密码错误',
      status: 401,
    });
  });

  it('422 的 detail 数组取第一条 msg，而不是显示 [object Object]', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        jsonResponse(
          {
            detail: [
              { loc: ['body', 'message'], msg: 'String should have at most 4000 characters' },
              { loc: ['body', 'decision'], msg: 'other' },
            ],
          },
          422,
        ),
      ),
    );

    const error = await login({ account: 'demo', password: 'x' }).catch((reason) => reason);

    expect(error).toBeInstanceOf(ApiError);
    expect(error.message).toBe('String should have at most 4000 characters');
    expect(error.status).toBe(422);
  });

  it('无法解析响应体时退回默认文案', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(new Response('boom', { status: 500 })),
    );

    await expect(login({ account: 'demo', password: 'x' })).rejects.toMatchObject({
      message: '请求失败，请稍后重试',
    });
  });
});

describe('streamChat', () => {
  beforeEach(() => {
    document.cookie = 'csrf_token=token-123; path=/';
  });

  it('解析 message / additional_info / interrupt / done 事件', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      sseResponse([
        'event: message\ndata: 等待期\n\n',
        'event: message\ndata: 180 天\n\n',
        'event: additional_info\ndata: {"ref-001":{"clause_name":"a.pdf"}}\n\n',
        'event: interrupt\ndata: {"plan":{"id":"p1"},"confirm_info":"是否保存","action":["approve","reject"]}\n\n',
        'event: done\ndata: [DONE]\n\n',
      ]),
    );
    vi.stubGlobal('fetch', fetchMock);

    const chunks: string[] = [];
    const infos: unknown[] = [];
    const interrupts: unknown[] = [];

    await streamChat(
      'thread-1',
      { message: '等待期多久' },
      {
        onMessage: (chunk) => chunks.push(chunk),
        onAdditionalInfo: (info) => infos.push(info),
        onInterrupt: (interrupt) => interrupts.push(interrupt),
      },
    );

    expect(chunks.join('')).toBe('等待期180 天');
    expect(infos).toHaveLength(1);
    expect(interrupts).toHaveLength(1);
    expect((interrupts[0] as { plan: { id: string } }).plan.id).toBe('p1');

    const [, init] = fetchMock.mock.calls[0];
    expect(init.headers['X-CSRF-Token']).toBe('token-123');
    expect(init.credentials).toBe('include');
  });

  it('compliance_warning 事件透传规则列表给 onComplianceWarning', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        sseResponse(['event: compliance_warning\ndata: {"rules": ["承诺收益"]}\n\n']),
      ),
    );

    const warnings: string[][] = [];
    await streamChat(
      't',
      { message: 'x' },
      { onMessage: () => {}, onComplianceWarning: (rules) => warnings.push(rules) },
    );

    expect(warnings).toEqual([['承诺收益']]);
  });

  it('compliance_warning 事件规则为空时不触发回调', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(sseResponse(['event: compliance_warning\ndata: {"rules": []}\n\n'])),
    );

    const onComplianceWarning = vi.fn();
    await streamChat(
      't',
      { message: 'x' },
      { onMessage: () => {}, onComplianceWarning },
    );

    expect(onComplianceWarning).not.toHaveBeenCalled();
  });

  it('done 事件携带 message_id 时透传给 onDone', async () => {    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        sseResponse([
          'event: message\ndata: 答案\n\n',
          'event: done\ndata: {"message_id": "msg-42"}\n\n',
        ]),
      ),
    );

    const dones: Array<{ message_id: string | null }> = [];
    await streamChat(
      't',
      { message: 'x' },
      { onMessage: () => {}, onDone: (payload) => dones.push(payload) },
    );

    expect(dones).toEqual([{ message_id: 'msg-42' }]);
  });

  it('done 事件没有 message_id 时透传 null（interrupt 流程）', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(sseResponse(['event: done\ndata: {"message_id": null}\n\n'])),
    );

    const dones: Array<{ message_id: string | null }> = [];
    await streamChat(
      't',
      { message: 'x' },
      { onMessage: () => {}, onDone: (payload) => dones.push(payload) },
    );

    expect(dones).toEqual([{ message_id: null }]);
  });

  it('把跨多个 chunk 切分的事件正确拼回', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(sseResponse(['event: mess', 'age\ndata: 半', '句\n\n'])),
    );

    const chunks: string[] = [];
    await streamChat('t', { message: 'x' }, { onMessage: (chunk) => chunks.push(chunk) });

    expect(chunks).toEqual(['半句']);
  });

  it('收到 error 事件时抛出 ApiError，而不是静默结束', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        sseResponse([
          'event: message\ndata: 半截回答\n\n',
          'event: error\ndata: 模型服务暂时不可用，请稍后重试。\n\n',
          'event: done\ndata: [DONE]\n\n',
        ]),
      ),
    );

    const chunks: string[] = [];
    const promise = streamChat('t', { message: 'x' }, { onMessage: (chunk) => chunks.push(chunk) });

    await expect(promise).rejects.toMatchObject({
      message: '模型服务暂时不可用，请稍后重试。',
      status: 500,
    });
    expect(chunks).toEqual(['半截回答']);
  });

  it('HTTP 非 2xx 时抛出带后端文案的错误', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(jsonResponse({ code: 'RATE_LIMITED', message: '请求过于频繁' }, 429)),
    );

    await expect(streamChat('t', { message: 'x' }, { onMessage: () => {} })).rejects.toMatchObject({
      message: '请求过于频繁',
      status: 429,
    });
  });
});