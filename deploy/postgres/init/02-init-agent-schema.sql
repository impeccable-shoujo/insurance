CREATE TABLE IF NOT EXISTS chat_threads (
    id UUID PRIMARY KEY,
    user_id BIGINT NOT NULL,
    title VARCHAR(200) NOT NULL DEFAULT '新会话',
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_chat_threads_user_updated
    ON chat_threads(user_id, updated_at DESC);

CREATE TABLE IF NOT EXISTS parent_chunks (
    id UUID PRIMARY KEY,
    product_id BIGINT NOT NULL,
    clause_name VARCHAR(300) NOT NULL,
    section_path TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    content TEXT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_parent_chunks_product
    ON parent_chunks(product_id);

CREATE TABLE IF NOT EXISTS answer_feedback (
    id UUID PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id),
    thread_id UUID NOT NULL,
    message_id VARCHAR(64) NOT NULL,
    rating VARCHAR(10) NOT NULL,
    reason TEXT,
    message_snippet TEXT,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_answer_feedback_rating CHECK (rating IN ('up', 'down')),
    CONSTRAINT uk_answer_feedback_user_thread_message UNIQUE (user_id, thread_id, message_id)
);

CREATE INDEX IF NOT EXISTS idx_answer_feedback_user_created
    ON answer_feedback(user_id, created_at DESC);

CREATE TABLE IF NOT EXISTS compliance_events (
    id UUID PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id),
    thread_id UUID NOT NULL,
    message_id VARCHAR(64),
    matched_rules TEXT[] NOT NULL,
    answer_snippet TEXT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_compliance_events_created
    ON compliance_events(created_at DESC);

CREATE TABLE IF NOT EXISTS rag_ingest_state (
    product_id BIGINT PRIMARY KEY,
    active_parent_ids TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    pending_parent_ids TEXT[],
    status VARCHAR(20) NOT NULL DEFAULT 'active',
    error TEXT,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

COMMENT ON TABLE chat_threads IS '用户与智能客服的会话元数据，消息正文由 LangGraph Checkpointer 保存';
COMMENT ON COLUMN chat_threads.id IS '会话主键，同时作为 LangGraph thread_id';
COMMENT ON COLUMN chat_threads.user_id IS 'JWT 中解析出的业务用户主键';
COMMENT ON COLUMN chat_threads.title IS '会话列表展示标题';
COMMENT ON COLUMN chat_threads.created_at IS '会话创建时间';
COMMENT ON COLUMN chat_threads.updated_at IS '最后一次对话或修改标题的时间';

COMMENT ON TABLE compliance_events IS 'AI 回答合规红线命中留痕：检测到承诺性话术时记录，供运营审计与词表调优';
COMMENT ON COLUMN compliance_events.id IS '留痕主键';
COMMENT ON COLUMN compliance_events.user_id IS '发起会话的用户';
COMMENT ON COLUMN compliance_events.thread_id IS '会话主键，对应 LangGraph thread_id';
COMMENT ON COLUMN compliance_events.message_id IS '命中的 AI 消息 ID（interrupt 流程或解析失败时为空）';
COMMENT ON COLUMN compliance_events.matched_rules IS '命中的红线规则名列表，如 {承诺收益}';
COMMENT ON COLUMN compliance_events.answer_snippet IS '命中的回答正文（完整累积文本，用于复核上下文）';
COMMENT ON COLUMN compliance_events.created_at IS '创建时间';

COMMENT ON TABLE answer_feedback IS '用户对 AI 回答的评价（点赞/点踩），用于后续评测与调优';COMMENT ON COLUMN answer_feedback.id IS '反馈主键';
COMMENT ON COLUMN answer_feedback.user_id IS '评价所属用户';
COMMENT ON COLUMN answer_feedback.thread_id IS '会话主键，对应 LangGraph thread_id';
COMMENT ON COLUMN answer_feedback.message_id IS '被评价的 AI 消息 ID（LangGraph AIMessage id）';
COMMENT ON COLUMN answer_feedback.rating IS '评价：up 点赞 / down 点踩';
COMMENT ON COLUMN answer_feedback.reason IS '用户补充的一句话原因，可为空';
COMMENT ON COLUMN answer_feedback.message_snippet IS '回答正文前 500 字快照，脱离 Checkpointer 也能复盘';
COMMENT ON COLUMN answer_feedback.created_at IS '创建时间';

COMMENT ON TABLE rag_ingest_state IS 'RAG 入库状态：只有 active_parent_ids 中的父块对检索可见';
COMMENT ON COLUMN rag_ingest_state.product_id IS '保险产品主键';
COMMENT ON COLUMN rag_ingest_state.active_parent_ids IS '当前生效的父块 ID 集合';
COMMENT ON COLUMN rag_ingest_state.pending_parent_ids IS '正在写入、尚未生效的父块 ID 集合';
COMMENT ON COLUMN rag_ingest_state.status IS 'active/pending/failed';
COMMENT ON COLUMN rag_ingest_state.error IS '最近一次失败原因';
COMMENT ON COLUMN rag_ingest_state.updated_at IS '状态最后更新时间';

COMMENT ON TABLE parent_chunks IS '用于完整上下文和引用展示的父知识块';
COMMENT ON COLUMN parent_chunks.id IS '父块主键';
COMMENT ON COLUMN parent_chunks.product_id IS '关联的保险产品主键';
COMMENT ON COLUMN parent_chunks.clause_name IS '条款文件名，包含 .pdf 后缀';
COMMENT ON COLUMN parent_chunks.section_path IS 'Markdown 标题层级路径';
COMMENT ON COLUMN parent_chunks.content IS '父块完整正文';
COMMENT ON COLUMN parent_chunks.created_at IS '创建时间';
