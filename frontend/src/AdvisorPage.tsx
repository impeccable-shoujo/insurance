import {
  ArrowLeftOutlined,
  CustomerServiceOutlined,
  FileTextOutlined,
  SafetyCertificateOutlined,
  SendOutlined,
} from '@ant-design/icons';
import { Alert, Button, Drawer, Input, Modal, Spin } from 'antd';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';

import { attachInfoToLastAssistantMessage, normalizeAdditionalInfo } from './additionalInfo';
import {
  createChatThread,
  deleteChatThread,
  deleteFeedback,
  getChatHistory,
  getInsurancePlan,
  listChatThreads,
  listThreadFeedback,
  renameChatThread,
  streamChat,
  submitFeedback,
} from './api';
import { MessageContent } from './chat/MessageContent';
import { PlanInterruptCard } from './chat/PlanInterruptCard';
import { ClauseSourceDetail, type SelectedSource } from './chat/source';
import {
  collectPlanIds,
  isUnauthorized,
  mergePlanItemStatuses,
  normalizeHistoryMessages,
  type ApplyProductTarget,
  type ProductPlanStatus,
} from './chat/shared';
import { ThreadPanel } from './chat/ThreadPanel';
import type { AuthSession, FeedbackRating, PlanInterrupt } from './types';
import type { ChatMessage, ChatThread } from './types';

interface AdvisorPageProps {
  session: AuthSession;
  onBack: () => void;
  onSessionExpired: () => void;
  onApplyProduct: (target: ApplyProductTarget) => void;
  onClaim: () => void;
}

function isAbortError(reason: unknown): boolean {
  return reason instanceof DOMException && reason.name === 'AbortError';
}

export function AdvisorPage({ session, onBack, onSessionExpired, onApplyProduct, onClaim }: AdvisorPageProps) {
  const [threads, setThreads] = useState<ChatThread[]>([]);
  const [activeThreadId, setActiveThreadId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState('');
  const [loadingThreads, setLoadingThreads] = useState(true);
  const [loadingMessages, setLoadingMessages] = useState(false);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [pendingInterrupt, setPendingInterrupt] = useState<PlanInterrupt | null>(null);
  const [renamingThread, setRenamingThread] = useState<ChatThread | null>(null);
  const [renameTitle, setRenameTitle] = useState('');
  const [rejectReasonOpen, setRejectReasonOpen] = useState(false);
  const [rejectReason, setRejectReason] = useState('');
  const [selectedSource, setSelectedSource] = useState<SelectedSource | null>(null);
  const [planItemStatuses, setPlanItemStatuses] = useState<Record<string, ProductPlanStatus>>({});
  const [feedbackMap, setFeedbackMap] = useState<Record<string, FeedbackRating>>({});
  const bottomRef = useRef<HTMLDivElement | null>(null);
  const streamAbortRef = useRef<AbortController | null>(null);
  const planIdsKey = useMemo(
    () => collectPlanIds(messages, pendingInterrupt).join('|'),
    [messages, pendingInterrupt],
  );

  const loadMessages = useCallback(async (threadId: string) => {
    setLoadingMessages(true);
    setError(null);
    try {
      const history = await getChatHistory(threadId);
      setMessages(normalizeHistoryMessages(history.messages));
      setPendingInterrupt(history.interrupt);
    } catch (reason) {
      if (isUnauthorized(reason)) {
        onSessionExpired();
        return;
      }
      setError(reason instanceof Error ? reason.message : '会话历史加载失败');
    } finally {
      setLoadingMessages(false);
    }
    // 已评状态独立加载：失败只影响"已评"高亮，不阻断历史消息展示
    try {
      const feedback = await listThreadFeedback(threadId);
      setFeedbackMap(
        Object.fromEntries(feedback.map((item) => [item.message_id, item.rating])),
      );
    } catch {
      setFeedbackMap({});
    }
  }, [onSessionExpired]);

  const abortInFlightStream = useCallback(() => {
    streamAbortRef.current?.abort();
    streamAbortRef.current = null;
  }, []);

  const openThread = useCallback(async (threadId: string) => {
    abortInFlightStream();
    setActiveThreadId(threadId);
    await loadMessages(threadId);
  }, [abortInFlightStream, loadMessages]);

  const createThread = useCallback(async () => {
    const thread = await createChatThread();
    setThreads((current) => [thread, ...current]);
    setActiveThreadId(thread.id);
    setMessages([]);
    setPendingInterrupt(null);
    setFeedbackMap({});
    return thread;
  }, []);

  async function startNewThread() {
    abortInFlightStream();
    setError(null);
    try {
      await createThread();
    } catch (reason) {
      if (isUnauthorized(reason)) {
        onSessionExpired();
        return;
      }
      setError(reason instanceof Error ? reason.message : '新建会话失败');
    }
  }

  async function renameThread() {
    if (!renamingThread) return;
    const title = renameTitle.trim();
    if (!title) return;
    setError(null);
    try {
      const updated = await renameChatThread(renamingThread.id, title);
      setThreads((current) =>
        current.map((thread) => (thread.id === updated.id ? updated : thread)),
      );
      setRenamingThread(null);
      setRenameTitle('');
    } catch (reason) {
      if (isUnauthorized(reason)) {
        onSessionExpired();
        return;
      }
      setError(reason instanceof Error ? reason.message : '重命名会话失败');
    }
  }

  async function deleteThread(threadId: string) {
    setError(null);
    try {
      await deleteChatThread(threadId);
      const nextThreads = threads.filter((thread) => thread.id !== threadId);
      setThreads(nextThreads);
      if (activeThreadId === threadId) {
        abortInFlightStream();
        const nextActive = nextThreads[0];
        setActiveThreadId(nextActive?.id ?? null);
        setMessages([]);
        setPendingInterrupt(null);
        setFeedbackMap({});
        if (nextActive) await loadMessages(nextActive.id);
      }
    } catch (reason) {
      if (isUnauthorized(reason)) {
        onSessionExpired();
        return;
      }
      setError(reason instanceof Error ? reason.message : '删除会话失败');
    }
  }

  useEffect(() => {
    let ignore = false;
    async function loadThreads() {
      setLoadingThreads(true);
      setError(null);
      try {
        const loaded = await listChatThreads();
        if (ignore) return;
        if (loaded.length === 0) {
          const thread = await createChatThread();
          if (ignore) return;
          setThreads([thread]);
          setActiveThreadId(thread.id);
          setMessages([]);
          setPendingInterrupt(null);
          return;
        }
        setThreads(loaded);
        setActiveThreadId(loaded[0].id);
        await loadMessages(loaded[0].id);
      } catch (reason) {
        if (!ignore) {
          if (isUnauthorized(reason)) {
            onSessionExpired();
            return;
          }
          setError(reason instanceof Error ? reason.message : '会话加载失败');
        }
      } finally {
        if (!ignore) setLoadingThreads(false);
      }
    }
    void loadThreads();
    return () => {
      ignore = true;
    };
  }, [loadMessages, onSessionExpired]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [messages, sending]);

  useEffect(() => abortInFlightStream, [abortInFlightStream]);

  useEffect(() => {
    const planIds = planIdsKey ? planIdsKey.split('|') : [];
    if (planIds.length === 0) {
      setPlanItemStatuses({});
      return;
    }

    let ignore = false;
    async function refreshPlanItemStatuses() {
      try {
        const plans = await Promise.all(planIds.map((planId) => getInsurancePlan(planId)));
        if (!ignore) setPlanItemStatuses(mergePlanItemStatuses(plans));
      } catch (reason) {
        if (ignore) return;
        if (isUnauthorized(reason)) {
          onSessionExpired();
        }
      }
    }

    void refreshPlanItemStatuses();
    return () => {
      ignore = true;
    };
  }, [onSessionExpired, planIdsKey]);

  async function sendMessage() {
    const content = input.trim();
    if (!content || sending) return;
    setInput('');
    setSending(true);
    setError(null);
    setPendingInterrupt(null);
    const controller = new AbortController();
    streamAbortRef.current = controller;
    try {
      const threadId = activeThreadId ?? (await createThread()).id;
      setMessages((current) => [
        ...current,
        { role: 'user', content },
        { role: 'assistant', content: '' },
      ]);
      await streamChat(threadId, { message: content }, {
        onMessage: appendAssistantChunk,
        onAdditionalInfo: appendAdditionalInfo,
        onInterrupt: (interrupt) => {
          setPendingInterrupt(interrupt);
          removeEmptyAssistantMessage();
        },
        onComplianceWarning: attachComplianceToLastAssistant,
        onDone: attachMessageIdToLastAssistant,
      }, controller.signal);
      setThreads((current) =>
        current.map((thread) =>
          thread.id === threadId
            ? { ...thread, title: thread.title === '保险咨询' ? content.slice(0, 20) : thread.title }
            : thread,
        ),
      );
    } catch (reason) {
      if (isAbortError(reason)) return;
      if (isUnauthorized(reason)) {
        onSessionExpired();
        return;
      }
      setError(reason instanceof Error ? reason.message : '消息发送失败');
      setMessages((current) => current.filter((item) => item.content !== ''));
    } finally {
      if (streamAbortRef.current === controller) streamAbortRef.current = null;
      setSending(false);
    }
  }

  async function submitDecision(action: 'approve' | 'reject', reason?: string) {
    if (!activeThreadId || sending) return;
    const decision =
      action === 'approve'
        ? { action: 'approve' }
        : { action: 'reject', reject_reason: reason?.trim() || '用户未填写原因' };
    setPendingInterrupt(null);
    setSending(true);
    setError(null);
    const controller = new AbortController();
    streamAbortRef.current = controller;
    setMessages((current) => [
      ...current,
      {
        role: 'user',
        content: action === 'approve' ? '确认保存保险方案' : '取消保存保险方案',
      },
      { role: 'assistant', content: '' },
    ]);
    try {
      await streamChat(activeThreadId, { decision }, {
        onMessage: appendAssistantChunk,
        onAdditionalInfo: appendAdditionalInfo,
        onInterrupt: (interrupt) => {
          setPendingInterrupt(interrupt);
          removeEmptyAssistantMessage();
        },
        onComplianceWarning: attachComplianceToLastAssistant,
        onDone: attachMessageIdToLastAssistant,
      }, controller.signal);
    } catch (error) {
      if (isAbortError(error)) return;
      if (isUnauthorized(error)) {
        onSessionExpired();
        return;
      }
      setError(error instanceof Error ? error.message : '操作提交失败');
      removeEmptyAssistantMessage();
    } finally {
      if (streamAbortRef.current === controller) streamAbortRef.current = null;
      setSending(false);
    }
  }

  function appendAssistantChunk(chunk: string) {
    setMessages((current) => {
      const next = [...current];
      const last = next[next.length - 1];
      if (last?.role === 'assistant') {
        next[next.length - 1] = { ...last, content: last.content + chunk };
      }
      return next;
    });
  }

  function attachMessageIdToLastAssistant(payload: { message_id: string | null }) {
    const messageId = payload.message_id;
    if (!messageId) return;
    setMessages((current) => {
      const next = [...current];
      const last = next[next.length - 1];
      if (last?.role === 'assistant' && !last.id) {
        next[next.length - 1] = { ...last, id: messageId };
      }
      return next;
    });
  }

  function attachComplianceToLastAssistant(rules: string[]) {
    setMessages((current) => {
      const next = [...current];
      const last = next[next.length - 1];
      if (last?.role === 'assistant' && !last.complianceRules?.length) {
        next[next.length - 1] = { ...last, complianceRules: rules };
      }
      return next;
    });
  }

  async function handleFeedback(
    message: ChatMessage,
    rating: FeedbackRating | null,
    reason?: string,
  ) {
    if (!activeThreadId || !message.id || sending) return;
    const messageId = message.id;
    const current = feedbackMap[messageId] ?? null;
    try {
      if (current !== null && rating === null) {
        // 撤销评价
        await deleteFeedback(activeThreadId, messageId);
        setFeedbackMap((currentMap) => {
          const next = { ...currentMap };
          delete next[messageId];
          return next;
        });
        return;
      }
      if (rating !== null) {
        await submitFeedback(activeThreadId, messageId, rating, reason);
        setFeedbackMap((currentMap) => ({ ...currentMap, [messageId]: rating }));
      }
    } catch (caught) {
      if (isUnauthorized(caught)) {
        onSessionExpired();
        return;
      }
      setError(caught instanceof Error ? caught.message : '反馈提交失败');
    }
  }

  function appendAdditionalInfo(raw: unknown) {
    const info = normalizeAdditionalInfo(raw);
    setMessages((current) => attachInfoToLastAssistantMessage(current, info));
  }

  function removeEmptyAssistantMessage() {
    setMessages((current) => {
      const last = current[current.length - 1];
      if (last?.role === 'assistant' && last.content === '') {
        return current.slice(0, -1);
      }
      return current;
    });
  }

  return (
    <div className="advisor-page">
      <header className="advisor-header">
        <div className="brand">
          <span className="brand__mark"><SafetyCertificateOutlined /></span>
          <span><strong>安心保</strong><small>智能顾问</small></span>
        </div>
        <div>
          <span>{session.user.displayName || session.user.username}</span>
          <Button icon={<FileTextOutlined />} onClick={onClaim}>理赔服务</Button>
          <Button icon={<ArrowLeftOutlined />} onClick={onBack}>返回商城</Button>
        </div>
      </header>
      <main className="advisor-workspace">
        <ThreadPanel
          threads={threads}
          activeThreadId={activeThreadId}
          loading={loadingThreads}
          onOpen={(threadId) => void openThread(threadId)}
          onCreate={() => void startNewThread()}
          onRename={(thread) => {
            setRenamingThread(thread);
            setRenameTitle(thread.title);
          }}
          onDelete={(threadId) => void deleteThread(threadId)}
        />

        <section className="chat-panel">
          {error ? <Alert className="chat-alert" type="error" showIcon message={error} /> : null}
          <div className="chat-scroll">
            {loadingMessages ? (
              <div className="chat-loading"><Spin /></div>
            ) : messages.length === 0 ? (
              <div className="chat-empty">
                <CustomerServiceOutlined />
                <h1>你好，我是安心保智能顾问</h1>
                <p>告诉我你的年龄、职业、预算和关注的保障类型，我会协助你梳理保险方案。</p>
              </div>
            ) : (
              messages.map((message, index) => (
                <div className={`chat-message chat-message--${message.role}`} key={`${message.role}-${index}`}>
                  <div>
                    {message.content ? (
                      <MessageContent
                        message={message}
                        feedback={message.id ? feedbackMap[message.id] ?? null : undefined}
                        onApplyProduct={onApplyProduct}
                        planItemStatuses={planItemStatuses}
                        onSourceClick={(source, answerContent) =>
                          setSelectedSource({ source, answerContent })
                        }
                        onFeedback={(rating, reason) => void handleFeedback(message, rating, reason)}
                      />
                    ) : '正在整理回复...'}
                  </div>
                </div>
              ))
            )}
            {pendingInterrupt ? (
              <PlanInterruptCard
                interrupt={pendingInterrupt}
                loading={sending}
                onApprove={() => void submitDecision('approve')}
                onReject={() => {
                  setRejectReason('');
                  setRejectReasonOpen(true);
                }}
                onApplyProduct={onApplyProduct}
                planItemStatuses={planItemStatuses}
              />
            ) : null}
            <div ref={bottomRef} />
          </div>
          <div className="chat-composer">
            <Input.TextArea
              value={input}
              autoSize={{ minRows: 1, maxRows: 4 }}
              placeholder="描述你的保险需求，例如：30岁，有医保，预算每年3000元，想配置医疗险和重疾险"
              disabled={sending}
              onChange={(event) => setInput(event.target.value)}
              onPressEnter={(event) => {
                if (!event.shiftKey) {
                  event.preventDefault();
                  void sendMessage();
                }
              }}
            />
            <Button type="primary" icon={<SendOutlined />} loading={sending} onClick={() => void sendMessage()}>
              发送
            </Button>
          </div>
        </section>
      </main>
      <Modal
        open={renamingThread !== null}
        title="重命名会话"
        okText="保存"
        cancelText="取消"
        onOk={() => void renameThread()}
        onCancel={() => {
          setRenamingThread(null);
          setRenameTitle('');
        }}
      >
        <Input
          value={renameTitle}
          maxLength={80}
          placeholder="请输入会话名称"
          onChange={(event) => setRenameTitle(event.target.value)}
          onPressEnter={() => void renameThread()}
        />
      </Modal>
      <Modal
        open={rejectReasonOpen}
        title="取消保存方案"
        okText="提交"
        cancelText="返回"
        okButtonProps={{ disabled: !rejectReason.trim() }}
        onOk={() => {
          setRejectReasonOpen(false);
          void submitDecision('reject', rejectReason);
        }}
        onCancel={() => setRejectReasonOpen(false)}
      >
        <Input.TextArea
          value={rejectReason}
          autoSize={{ minRows: 3, maxRows: 5 }}
          maxLength={200}
          showCount
          placeholder="请填写取消原因，例如：费用太高了，我想换一个预算更低的方案"
          onChange={(event) => setRejectReason(event.target.value)}
        />
      </Modal>
      <Drawer
        open={selectedSource !== null}
        title="条款引用"
        width={680}
        onClose={() => setSelectedSource(null)}
      >
        {selectedSource ? (
          <ClauseSourceDetail
            answerContent={selectedSource.answerContent}
            source={selectedSource.source}
          />
        ) : null}
      </Drawer>
    </div>
  );
}
