import type {
  BackendUser,
  ChatHistory,
  ChatThread,
  ClaimPolicy,
  ClaimRecord,
  ClaimSubmitPayload,
  FeedbackRating,
  FeedbackSummary,
  InsuranceCategory,
  InsurancePlan,
  MarkInsuredResponse,
  PlanInterrupt,
  Product,
} from './types';

export const API_BASE = '/api/v1';

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

/**
 * 统一提取后端错误文案。
 * 业务错误是 `{code, message}`；FastAPI 的 422 是 `{detail: [{msg, loc}, ...]}`，
 * 直接取 detail 会把数组塞进 Error.message，界面上显示成 "[object Object]"。
 */
function errorMessage(body: unknown, fallback: string): string {
  if (!body || typeof body !== 'object') return fallback;
  const record = body as Record<string, unknown>;
  if (typeof record.message === 'string' && record.message.trim()) {
    return record.message;
  }
  if (typeof record.detail === 'string' && record.detail.trim()) {
    return record.detail;
  }
  if (Array.isArray(record.detail)) {
    for (const item of record.detail) {
      if (item && typeof item === 'object' && typeof (item as { msg?: unknown }).msg === 'string') {
        return (item as { msg: string }).msg;
      }
    }
  }
  return fallback;
}

const CSRF_COOKIE = 'csrf_token';
const CSRF_HEADER = 'X-CSRF-Token';

function csrfHeader(): Record<string, string> {
  const match = document.cookie.match(new RegExp(`(?:^|;\\s*)${CSRF_COOKIE}=([^;]*)`));
  return match ? { [CSRF_HEADER]: decodeURIComponent(match[1]) } : {};
}

function mutationHeaders(init?: RequestInit): Record<string, string> {
  const method = init?.method?.toUpperCase() ?? 'GET';
  const isMutation = method !== 'GET' && method !== 'HEAD' && method !== 'OPTIONS';
  return isMutation ? csrfHeader() : {};
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    credentials: 'include',
    headers: {
      'Content-Type': 'application/json',
      ...mutationHeaders(init),
      ...init?.headers,
    },
  });
  if (!response.ok) {
    const error = await response.json().catch(() => null);
    throw new ApiError(
      errorMessage(error, '请求失败，请稍后重试'),
      response.status,
    );
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return response.json() as Promise<T>;
}

export interface LoginPayload {
  account: string;
  password: string;
}

export interface RegisterPayload {
  username: string;
  email: string;
  password: string;
  display_name?: string;
}

export function login(payload: LoginPayload): Promise<BackendUser> {
  return request<BackendUser>('/auth/login', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function register(payload: RegisterPayload): Promise<BackendUser> {
  return request<BackendUser>('/auth/register', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function logout(): Promise<void> {
  await request('/auth/logout', { method: 'POST' });
}

export function getCurrentUser(signal?: AbortSignal): Promise<BackendUser> {
  return request<BackendUser>('/auth/me', { signal });
}

export function listProducts(
  category: InsuranceCategory | 'all',
  signal?: AbortSignal,
): Promise<Product[]> {
  const params = new URLSearchParams();
  if (category !== 'all') {
    params.set('category', category);
  }
  const query = params.toString();
  return request<Product[]>(`/products${query ? `?${query}` : ''}`, { signal });
}

export function markPlanItemInsured(
  planId: string,
  itemId: string,
): Promise<MarkInsuredResponse> {
  return request<MarkInsuredResponse>(
    `/insurance-plans/${encodeURIComponent(planId)}/items/${encodeURIComponent(itemId)}/insured`,
    { method: 'PATCH' },
  );
}

export function getInsurancePlan(planId: string): Promise<InsurancePlan> {
  return request<InsurancePlan>(`/insurance-plans/${encodeURIComponent(planId)}`);
}

export function listClaimPolicies(): Promise<ClaimPolicy[]> {
  return request<ClaimPolicy[]>('/claims/policies');
}

export function listClaims(): Promise<ClaimRecord[]> {
  return request<ClaimRecord[]>('/claims');
}

export function submitClaim(payload: ClaimSubmitPayload): Promise<ClaimRecord> {
  return request<ClaimRecord>('/claims', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function listChatThreads(): Promise<ChatThread[]> {
  return request<ChatThread[]>('/chat-threads');
}

export function createChatThread(title = '保险咨询'): Promise<ChatThread> {
  return request<ChatThread>('/chat-threads', {
    method: 'POST',
    body: JSON.stringify({ title }),
  });
}

export function getChatHistory(threadId: string): Promise<ChatHistory> {
  return request<ChatHistory>(`/chat-threads/${threadId}/messages`);
}

export function renameChatThread(threadId: string, title: string): Promise<ChatThread> {
  return request<ChatThread>(`/chat-threads/${threadId}`, {
    method: 'PATCH',
    body: JSON.stringify({ title }),
  });
}

export async function deleteChatThread(threadId: string): Promise<void> {
  await request<void>(`/chat-threads/${threadId}`, { method: 'DELETE' });
}

export function listThreadFeedback(threadId: string): Promise<FeedbackSummary[]> {
  return request<FeedbackSummary[]>(`/feedback/threads/${encodeURIComponent(threadId)}`);
}

export function submitFeedback(
  threadId: string,
  messageId: string,
  rating: FeedbackRating,
  reason?: string,
): Promise<unknown> {
  return request('/feedback', {
    method: 'POST',
    body: JSON.stringify({
      thread_id: threadId,
      message_id: messageId,
      rating,
      reason: reason?.trim() || null,
    }),
  });
}

export async function deleteFeedback(threadId: string, messageId: string): Promise<void> {
  await request<void>('/feedback', {
    method: 'DELETE',
    body: JSON.stringify({ thread_id: threadId, message_id: messageId }),
  });
}

export async function streamChat(
  threadId: string,
  input: { message?: string; decision?: Record<string, unknown> },
  handlers: {
    onMessage: (chunk: string) => void;
    onAdditionalInfo?: (info: unknown) => void;
    onInterrupt?: (interrupt: PlanInterrupt) => void;
    onComplianceWarning?: (rules: string[]) => void;
    onDone?: (payload: { message_id: string | null }) => void;
  },
  signal?: AbortSignal,
): Promise<void> {
  const response = await fetch(`${API_BASE}/chat`, {
    method: 'POST',
    credentials: 'include',
    signal,
    headers: {
      'Content-Type': 'application/json',
      ...csrfHeader(),
    },
    body: JSON.stringify({ thread_id: threadId, ...input }),
  });
  if (!response.ok || !response.body) {
    const error = await response.json().catch(() => null);
    throw new ApiError(
      errorMessage(error, '消息发送失败，请稍后重试'),
      response.status,
    );
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  const state: StreamState = { error: null };
  let buffer = '';
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const parts = buffer.split(/\r?\n\r?\n/);
    buffer = parts.pop() ?? '';
    parts.forEach((eventText) => handleSseEvent(eventText, handlers, state));
  }
  if (buffer.trim()) {
    handleSseEvent(buffer, handlers, state);
  }
  // 后端在流中推送了 error 事件：流本身没断，但这次回答是失败的
  if (state.error) {
    throw new ApiError(state.error, 500);
  }
}

interface StreamState {
  error: string | null;
}

function handleSseEvent(
  eventText: string,
  handlers: {
    onMessage: (chunk: string) => void;
    onAdditionalInfo?: (info: unknown) => void;
    onInterrupt?: (interrupt: PlanInterrupt) => void;
    onComplianceWarning?: (rules: string[]) => void;
    onDone?: (payload: { message_id: string | null }) => void;
  },
  state: StreamState,
) {
  const lines = eventText.split(/\r?\n/);
  const event = lines.find((line) => line.startsWith('event:'))?.slice(6).trim();
  const data = lines
    .filter((line) => line.startsWith('data:'))
    .map((line) => line.slice(5).trimStart())
    .join('\n');
  if (!data) return;
  if (event === 'message') {
    handlers.onMessage(parseSseMessage(data));
    return;
  }
  if (event === 'error') {
    state.error = parseSseMessage(data) || '模型服务暂时不可用，请稍后重试。';
    return;
  }
  if (event === 'interrupt') {
    const interrupt = parseInterrupt(data);
    if (interrupt) handlers.onInterrupt?.(interrupt);
    return;
  }
  if (event === 'additional_info') {
    handlers.onAdditionalInfo?.(parseJsonLike(data) ?? data);
    return;
  }
  if (event === 'compliance_warning') {
    const payload = parseJsonLike(data);
    const rules =
      payload && typeof payload === 'object' && Array.isArray((payload as { rules?: unknown }).rules)
        ? (payload as { rules: unknown[] }).rules.filter((rule): rule is string => typeof rule === 'string')
        : [];
    if (rules.length) {
      handlers.onComplianceWarning?.(rules);
    }
    return;
  }
  if (event === 'done') {
    const payload = parseJsonLike(data);
    const messageId =
      payload && typeof payload === 'object' && typeof (payload as { message_id?: unknown }).message_id === 'string'
        ? (payload as { message_id: string }).message_id
        : null;
    handlers.onDone?.({ message_id: messageId });
  }
}

function parseSseMessage(data: string): string {
  try {
    const value = JSON.parse(data) as unknown;
    return typeof value === 'string' ? value : JSON.stringify(value);
  } catch {
    return data;
  }
}

function parseInterrupt(data: string): PlanInterrupt | null {
  const parsed = parseJsonLike(data);
  const value = Array.isArray(parsed) ? parsed[0] : parsed;
  if (!value || typeof value !== 'object') return null;
  const candidate = value as Partial<PlanInterrupt>;
  if (!('plan' in candidate) || typeof candidate.confirm_info !== 'string') return null;
  return {
    plan: candidate.plan,
    confirm_info: candidate.confirm_info,
    action: Array.isArray(candidate.action)
      ? candidate.action.filter((item): item is 'approve' | 'reject' =>
          item === 'approve' || item === 'reject',
        )
      : ['approve', 'reject'],
  };
}

function parseJsonLike(data: string): unknown {
  try {
    return JSON.parse(data);
  } catch {
    return null;
  }
}
