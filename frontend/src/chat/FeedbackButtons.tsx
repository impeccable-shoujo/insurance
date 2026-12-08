import { DislikeOutlined, LikeOutlined } from '@ant-design/icons';
import { Input, Popconfirm, Space, Tooltip } from 'antd';
import { useState } from 'react';

import type { FeedbackRating } from '../types';

/**
 * AI 回答的点赞/点踩按钮。
 *
 * - 点赞直接提交；点踩弹出可选原因输入（不强制，可直接确认）；
 * - 再次点击当前评价 = 撤销（onRate(null)）；
 * - message.id 不存在时整个组件不渲染（见 MessageContent）。
 */
export function FeedbackButtons({
  value,
  disabled,
  onRate,
}: {
  value: FeedbackRating | null;
  disabled?: boolean;
  onRate: (rating: FeedbackRating | null, reason?: string) => void;
}) {
  const [reason, setReason] = useState('');
  const [popOpen, setPopOpen] = useState(false);

  const like = () => onRate(value === 'up' ? null : 'up');
  const dislike = () => {
    // 撤销不带 reason；首次点踩才带可选原因
    if (value === 'down') {
      onRate(null);
    } else {
      onRate('down', reason.trim() || undefined);
    }
    setReason('');
    setPopOpen(false);
  };

  const dislikeButton = (
    <Tooltip title={value === 'down' ? '撤销点踩' : '没有帮助'}>
      <button
        type="button"
        className={`feedback-btn${value === 'down' ? ' feedback-btn--active feedback-btn--down' : ''}`}
        disabled={disabled}
        aria-label="点踩"
        onClick={value === 'down' ? dislike : undefined}
      >
        <DislikeOutlined />
      </button>
    </Tooltip>
  );

  return (
    <div className="feedback-bar" data-testid="feedback-bar">
      <Space size={4}>
        <Tooltip title={value === 'up' ? '撤销点赞' : '有帮助'}>
          <button
            type="button"
            className={`feedback-btn${value === 'up' ? ' feedback-btn--active feedback-btn--up' : ''}`}
            disabled={disabled}
            aria-label="点赞"
            onClick={like}
          >
            <LikeOutlined />
          </button>
        </Tooltip>
        {value === 'down' ? (
          dislikeButton
        ) : (
          <Popconfirm
            title="哪里没有帮助？（可选）"
            open={popOpen}
            onOpenChange={setPopOpen}
            onConfirm={dislike}
            okText="提交"
            cancelText="取消"
            description={
              <Input
                value={reason}
                maxLength={200}
                placeholder="例如：引用的条款不对"
                onChange={(event) => setReason(event.target.value)}
              />
            }
          >
            {dislikeButton}
          </Popconfirm>
        )}
      </Space>
    </div>
  );
}
