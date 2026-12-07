import {
  DeleteOutlined,
  EditOutlined,
  MessageOutlined,
  PlusOutlined,
} from '@ant-design/icons';
import { Button, Empty, Popconfirm, Spin } from 'antd';

import type { ChatThread } from '../types';
import { formatThreadTime } from './shared';

interface ThreadPanelProps {
  threads: ChatThread[];
  activeThreadId: string | null;
  loading: boolean;
  onOpen: (threadId: string) => void;
  onCreate: () => void;
  onRename: (thread: ChatThread) => void;
  onDelete: (threadId: string) => void;
}

export function ThreadPanel({
  threads,
  activeThreadId,
  loading,
  onOpen,
  onCreate,
  onRename,
  onDelete,
}: ThreadPanelProps) {
  return (
    <aside className="thread-panel">
      <Button block type="primary" icon={<PlusOutlined />} onClick={onCreate}>
        新建咨询
      </Button>
      <div className="thread-list">
        {loading ? <Spin /> : null}
        {!loading && threads.length === 0 ? <Empty description="暂无会话" /> : null}
        {threads.map((thread) => (
          <div
            className={thread.id === activeThreadId ? 'thread-item is-active' : 'thread-item'}
            key={thread.id}
          >
            <button type="button" onClick={() => onOpen(thread.id)}>
              <MessageOutlined />
              <span className="thread-text">
                <strong>{thread.title}</strong>
                <small>{formatThreadTime(thread.updated_at)}</small>
              </span>
            </button>
            <div className="thread-actions">
              <Button
                type="text"
                size="small"
                icon={<EditOutlined />}
                onClick={() => onRename(thread)}
              />
              <Popconfirm
                title="删除会话"
                description="删除后会同时清理该会话的历史状态。"
                okText="删除"
                cancelText="取消"
                onConfirm={() => onDelete(thread.id)}
              >
                <Button type="text" danger size="small" icon={<DeleteOutlined />} />
              </Popconfirm>
            </div>
          </div>
        ))}
      </div>
    </aside>
  );
}
