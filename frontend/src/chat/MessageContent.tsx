import { FilePdfOutlined } from '@ant-design/icons';

import { MarkdownMessage } from '../MarkdownMessage';
import type { ChatMessage, ClauseSource, FeedbackRating } from '../types';
import { FeedbackButtons } from './FeedbackButtons';
import { PolicyInfoPanel } from './policy';
import { ProductInfoPanel } from './product';
import { buildSourceRefs, extractClauseSources, sourceReferenceLabel } from './source';
import type { ApplyProductTarget, ProductPlanStatus } from './shared';

export function MessageContent({
  message,
  feedback,
  onApplyProduct,
  planItemStatuses,
  onSourceClick,
  onFeedback,
}: {
  message: ChatMessage;
  feedback?: FeedbackRating | null;
  onApplyProduct: (target: ApplyProductTarget) => void;
  planItemStatuses: Record<string, ProductPlanStatus>;
  onSourceClick: (source: ClauseSource, answerContent: string) => void;
  onFeedback?: (rating: FeedbackRating | null, reason?: string) => void;
}) {
  const sources = extractClauseSources(message.additionalInfo);
  const sourceRefs = buildSourceRefs(message.content, sources);
  const sourceById = new Map(sources.map((source) => [source.source_id, source]));
  return (
    <>
      <MarkdownMessage
        content={message.content}
        sourceRefs={sourceRefs.map((item) => ({ sourceId: item.source.source_id, number: item.number }))}
        onSourceClick={(sourceId) => {
          const source = sourceById.get(sourceId);
          if (source) onSourceClick(source, message.content);
        }}
      />
      {sourceRefs.length ? (
        <div className="source-list">
          <strong>引用来源</strong>
          {sourceRefs.map((item) => (
            <button
              key={item.source.source_id}
              type="button"
              onClick={() => onSourceClick(item.source, message.content)}
            >
              <span>[{item.number}]</span>
              <FilePdfOutlined />
              <span>{sourceReferenceLabel(item.source)}</span>
            </button>
          ))}
        </div>
      ) : null}
      {message.role === 'assistant' && message.id && onFeedback ? (
        <FeedbackButtons value={feedback ?? null} onRate={onFeedback} />
      ) : null}
      <ProductInfoPanel
        info={message.additionalInfo}
        onApplyProduct={onApplyProduct}
        planItemStatuses={planItemStatuses}
      />
      <PolicyInfoPanel info={message.additionalInfo} />
    </>
  );
}
