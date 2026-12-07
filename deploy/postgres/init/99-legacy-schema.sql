-- LEGACY：改造前 Java 业务服务遗留的表结构，当前后端没有任何代码引用。
--
-- 保留原因：历史迁移链完整、演示时能看到数据。删除前请确认：
--   grep -rn "orders\|rate_plans\|premium_quotes\|product_pricing" backend --include=*.py
-- 并在删除后同步 backend/migrations/schema_scope.py 与 deploy/postgres/init/README.md。
--
-- 注意：本文件在 01-init-biz-schema.sql 之后执行，依赖其中的 users / products 表。


-- ==== V1__baseline.sql ====
CREATE TABLE IF NOT EXISTS app_metadata (
    key VARCHAR(100) PRIMARY KEY,
    value TEXT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO app_metadata(key, value)
VALUES ('schema', 'business-service-baseline')
ON CONFLICT (key) DO NOTHING;

CREATE TABLE IF NOT EXISTS rate_table_files (
    id UUID PRIMARY KEY,
    product_id BIGINT NOT NULL REFERENCES products(id),
    file_name VARCHAR(300) NOT NULL,
    file_path VARCHAR(500) NOT NULL,
    file_hash VARCHAR(64),
    parser_version VARCHAR(50),
    status VARCHAR(20) NOT NULL DEFAULT 'pending',
    validation_report JSONB,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    activated_at TIMESTAMP WITH TIME ZONE,
    CONSTRAINT chk_rate_table_files_status CHECK (status IN ('pending', 'parsed', 'validated', 'active', 'failed'))
);

CREATE TABLE IF NOT EXISTS rate_plans (
    id UUID PRIMARY KEY,
    product_id BIGINT NOT NULL REFERENCES products(id),
    plan_code VARCHAR(80) NOT NULL,
    plan_name VARCHAR(200) NOT NULL,
    rate_type VARCHAR(50) NOT NULL,
    currency VARCHAR(10) NOT NULL DEFAULT 'CNY',
    required_params JSONB NOT NULL DEFAULT '[]'::jsonb,
    optional_params JSONB NOT NULL DEFAULT '[]'::jsonb,
    status VARCHAR(20) NOT NULL DEFAULT 'active',
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uk_rate_plans_product_code UNIQUE (product_id, plan_code),
    CONSTRAINT chk_rate_plans_status CHECK (status IN ('active', 'inactive')),
    CONSTRAINT chk_rate_plans_type CHECK (rate_type IN (
        'fixed_plan_premium',
        'age_band_plan_premium',
        'per_1000_sum_assured',
        'per_10000_sum_assured',
        'coverage_amount_matrix',
        'rider_rate'
    ))
);

CREATE TABLE IF NOT EXISTS rate_table_items (
    id UUID PRIMARY KEY,
    rate_file_id UUID REFERENCES rate_table_files(id),
    product_id BIGINT NOT NULL REFERENCES products(id),
    plan_code VARCHAR(80) NOT NULL,
    rate_type VARCHAR(50) NOT NULL,
    age_min INT,
    age_max INT,
    gender VARCHAR(20) NOT NULL DEFAULT 'all',
    occupation_class VARCHAR(20) NOT NULL DEFAULT 'all',
    social_security VARCHAR(20) NOT NULL DEFAULT 'all',
    payment_period VARCHAR(50),
    coverage_period VARCHAR(50),
    coverage_amount DECIMAL(14,2),
    deductible DECIMAL(14,2),
    dimensions JSONB NOT NULL DEFAULT '{}'::jsonb,
    rate_value DECIMAL(18,6),
    premium DECIMAL(14,2),
    source_page INT,
    source_table VARCHAR(200),
    status VARCHAR(20) NOT NULL DEFAULT 'active',
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_rate_table_items_status CHECK (status IN ('active', 'inactive')),
    CONSTRAINT chk_rate_table_items_gender CHECK (gender IN ('male', 'female', 'unisex', 'all')),
    CONSTRAINT chk_rate_table_items_social_security CHECK (social_security IN ('yes', 'no', 'all')),
    CONSTRAINT chk_rate_table_items_non_negative CHECK (
        (rate_value IS NULL OR rate_value >= 0)
        AND (premium IS NULL OR premium >= 0)
    )
);

CREATE TABLE IF NOT EXISTS premium_quotes (
    id UUID PRIMARY KEY,
    user_id BIGINT REFERENCES users(id),
    product_id BIGINT NOT NULL REFERENCES products(id),
    request_params JSONB NOT NULL,
    result JSONB NOT NULL,
    total_premium DECIMAL(14,2) NOT NULL,
    pricing_mode VARCHAR(30) NOT NULL,
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_premium_quotes_pricing_mode CHECK (pricing_mode IN ('table', 'demo_formula'))
);

CREATE TABLE IF NOT EXISTS orders (
    id UUID PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id),
    thread_id UUID,
    order_number VARCHAR(40) NOT NULL UNIQUE,
    confirmation_id VARCHAR(60) UNIQUE,
    idempotency_key VARCHAR(160) UNIQUE,
    items JSONB NOT NULL,
    quote_ids UUID[] NOT NULL DEFAULT '{}',
    total_premium DECIMAL(14,2) NOT NULL,
    recommendation_snapshot JSONB,
    status VARCHAR(30) NOT NULL DEFAULT 'pending_payment',
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_orders_status CHECK (status IN ('pending_payment', 'pending_policy', 'paid', 'completed', 'cancelled'))
);

CREATE INDEX IF NOT EXISTS idx_rate_items_lookup
    ON rate_table_items(product_id, plan_code, age_min, age_max, gender, payment_period, coverage_period, status);

CREATE INDEX IF NOT EXISTS idx_rate_items_dimensions ON rate_table_items USING GIN(dimensions);

CREATE INDEX IF NOT EXISTS idx_premium_quotes_user ON premium_quotes(user_id);

CREATE INDEX IF NOT EXISTS idx_orders_user ON orders(user_id);

CREATE INDEX IF NOT EXISTS idx_orders_idempotency ON orders(idempotency_key);

INSERT INTO rate_table_files (id, product_id, file_name, file_path, status)
VALUES
('10000000-0000-0000-0000-000000000001', 2, '复星联合优选K重疾险(达尔文12号)费率表.pdf', 'data/raw/rate_tables/复星联合优选K重疾险(达尔文12号)费率表.pdf', 'pending'),
('10000000-0000-0000-0000-000000000002', 3, '复星联合医联有盟重疾险费率表.pdf', 'data/raw/rate_tables/复星联合医联有盟重疾险费率表.pdf', 'pending'),
('10000000-0000-0000-0000-000000000003', 4, '复星联合优选二号长期住院医疗险(星相守2号)费率表.pdf', 'data/raw/rate_tables/复星联合优选二号长期住院医疗险(星相守2号)费率表.pdf', 'pending'),
('10000000-0000-0000-0000-000000000004', 6, '众安尊享e生百万医疗险2026版费率表.pdf', 'data/raw/rate_tables/众安尊享e生百万医疗险2026版费率表.pdf', 'pending'),
('10000000-0000-0000-0000-000000000005', 10, '太平洋小蜜蜂6号综合意外险费率表.pdf', 'data/raw/rate_tables/太平洋小蜜蜂6号综合意外险费率表.pdf', 'pending'),
('10000000-0000-0000-0000-000000000006', 11, '太平洋小蜜蜂6号玫瑰版综合意外险费率表.pdf', 'data/raw/rate_tables/太平洋小蜜蜂6号玫瑰版综合意外险费率表.pdf', 'pending'),
('10000000-0000-0000-0000-000000000007', 12, '人保小学童2号Pro学平险费率表.pdf', 'data/raw/rate_tables/人保小学童2号Pro学平险费率表.pdf', 'pending'),
('10000000-0000-0000-0000-000000000008', 7, '中英人寿福满佳C款(悦享版)终身寿险分红型费率表.pdf', 'data/raw/rate_tables/中英人寿福满佳C款(悦享版)终身寿险分红型费率表.pdf', 'pending'),
('10000000-0000-0000-0000-000000000009', 8, '太平洋福有余2025终身寿险分红型费率表.pdf', 'data/raw/rate_tables/太平洋福有余2025终身寿险分红型费率表.pdf', 'pending'),
('10000000-0000-0000-0000-000000000010', 9, '新华人寿E增福优享版终身寿险互联网费率表.pdf', 'data/raw/rate_tables/新华人寿E增福优享版终身寿险互联网费率表.pdf', 'pending')
ON CONFLICT (id) DO NOTHING;

-- ==== V4__order_idempotency_and_demo_user.sql ====
ALTER TABLE orders
    ADD COLUMN IF NOT EXISTS idempotency_fingerprint VARCHAR(64);

-- ==== V5__seed_structured_rate_tables.sql ====
UPDATE rate_table_files
SET status = 'active',
    parser_version = COALESCE(parser_version, 'manual_seed_v1'),
    activated_at = COALESCE(activated_at, CURRENT_TIMESTAMP)
WHERE id IN (
    '10000000-0000-0000-0000-000000000001',
    '10000000-0000-0000-0000-000000000004',
    '10000000-0000-0000-0000-000000000005'
);

INSERT INTO rate_plans (
    id, product_id, plan_code, plan_name, rate_type,
    required_params, optional_params, status
)
VALUES
('20000000-0000-0000-0000-000000000001', 2, 'standard', '标准责任', 'per_10000_sum_assured',
 '["age","gender","coverage_amount","payment_period","coverage_period"]'::jsonb,
 '["occupation_class","social_security"]'::jsonb, 'active'),
('20000000-0000-0000-0000-000000000002', 6, 'standard', '标准计划', 'age_band_plan_premium',
 '["age","social_security","deductible"]'::jsonb,
 '["gender","occupation_class"]'::jsonb, 'active'),
('20000000-0000-0000-0000-000000000003', 10, 'standard', '标准计划', 'fixed_plan_premium',
 '["coverage_amount","occupation_class"]'::jsonb,
 '["age","gender"]'::jsonb, 'active')
ON CONFLICT (product_id, plan_code) DO UPDATE
SET plan_name = EXCLUDED.plan_name,
    rate_type = EXCLUDED.rate_type,
    required_params = EXCLUDED.required_params,
    optional_params = EXCLUDED.optional_params,
    status = EXCLUDED.status,
    updated_at = CURRENT_TIMESTAMP;

INSERT INTO rate_table_items (
    id, rate_file_id, product_id, plan_code, rate_type,
    age_min, age_max, gender, occupation_class, social_security,
    payment_period, coverage_period, coverage_amount, deductible,
    dimensions, rate_value, premium, source_page, source_table, status
)
VALUES
('30000000-0000-0000-0000-000000000001',
 '10000000-0000-0000-0000-000000000001', 2, 'standard', 'per_10000_sum_assured',
 30, 30, 'female', 'all', 'all',
 '20y', 'lifetime', NULL, NULL,
 '{"note":"manual sample from structured rate table pipeline"}'::jsonb, 78.000000, NULL, 3, '女性30岁20年交终身费率样例', 'active'),
('30000000-0000-0000-0000-000000000002',
 '10000000-0000-0000-0000-000000000001', 2, 'standard', 'per_10000_sum_assured',
 30, 30, 'male', 'all', 'all',
 '20y', 'lifetime', NULL, NULL,
 '{"note":"manual sample from structured rate table pipeline"}'::jsonb, 86.000000, NULL, 3, '男性30岁20年交终身费率样例', 'active'),
('30000000-0000-0000-0000-000000000003',
 '10000000-0000-0000-0000-000000000004', 6, 'standard', 'age_band_plan_premium',
 0, 30, 'all', 'all', 'yes',
 'annual', '1y', 1000000.00, 10000.00,
 '{"note":"manual sample from structured rate table pipeline"}'::jsonb, NULL, 350.00, 2, '有社保1万免赔0-30岁样例', 'active'),
('30000000-0000-0000-0000-000000000004',
 '10000000-0000-0000-0000-000000000004', 6, 'standard', 'age_band_plan_premium',
 31, 50, 'all', 'all', 'yes',
 'annual', '1y', 1000000.00, 10000.00,
 '{"note":"manual sample from structured rate table pipeline"}'::jsonb, NULL, 600.00, 2, '有社保1万免赔31-50岁样例', 'active'),
('30000000-0000-0000-0000-000000000005',
 '10000000-0000-0000-0000-000000000004', 6, 'standard', 'age_band_plan_premium',
 51, 70, 'all', 'all', 'yes',
 'annual', '1y', 1000000.00, 10000.00,
 '{"note":"manual sample from structured rate table pipeline"}'::jsonb, NULL, 1200.00, 2, '有社保1万免赔51-70岁样例', 'active'),
('30000000-0000-0000-0000-000000000006',
 '10000000-0000-0000-0000-000000000005', 10, 'standard', 'fixed_plan_premium',
 NULL, NULL, 'all', '1', 'all',
 'annual', NULL, 500000.00, NULL,
 '{"note":"manual sample from structured rate table pipeline"}'::jsonb, NULL, 136.00, 1, '综合意外标准计划样例', 'active')
ON CONFLICT (id) DO NOTHING;

-- ==== V6__pricing_schema_mock_adapter.sql ====
CREATE TABLE IF NOT EXISTS product_pricing_schemas (
    id UUID PRIMARY KEY,
    product_id BIGINT NOT NULL REFERENCES products(id),
    scenario VARCHAR(80) NOT NULL DEFAULT 'premium_by_coverage',
    schema_version VARCHAR(80) NOT NULL,
    schema_json JSONB NOT NULL,
    schema_hash VARCHAR(64),
    status VARCHAR(20) NOT NULL DEFAULT 'draft',
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    activated_at TIMESTAMP WITH TIME ZONE,
    CONSTRAINT uk_product_pricing_schema_version UNIQUE (product_id, scenario, schema_version),
    CONSTRAINT chk_product_pricing_schemas_status CHECK (status IN ('draft', 'active', 'inactive'))
);

CREATE TABLE IF NOT EXISTS insurer_api_adapters (
    id UUID PRIMARY KEY,
    insurer_code VARCHAR(80) NOT NULL UNIQUE,
    adapter_type VARCHAR(40) NOT NULL,
    adapter_name VARCHAR(120) NOT NULL,
    base_url VARCHAR(500),
    auth_type VARCHAR(40) NOT NULL DEFAULT 'none',
    config JSONB NOT NULL DEFAULT '{}'::jsonb,
    status VARCHAR(20) NOT NULL DEFAULT 'active',
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_insurer_api_adapters_type CHECK (adapter_type IN ('mock', 'http')),
    CONSTRAINT chk_insurer_api_adapters_status CHECK (status IN ('active', 'inactive'))
);

CREATE TABLE IF NOT EXISTS product_pricing_bindings (
    id UUID PRIMARY KEY,
    product_id BIGINT NOT NULL REFERENCES products(id),
    pricing_schema_id UUID NOT NULL REFERENCES product_pricing_schemas(id),
    adapter_id UUID NOT NULL REFERENCES insurer_api_adapters(id),
    external_product_code VARCHAR(120) NOT NULL,
    api_code VARCHAR(120) NOT NULL,
    field_mapping JSONB NOT NULL DEFAULT '{}'::jsonb,
    response_mapping JSONB NOT NULL DEFAULT '{}'::jsonb,
    mock_config JSONB NOT NULL DEFAULT '{}'::jsonb,
    status VARCHAR(20) NOT NULL DEFAULT 'active',
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_product_pricing_bindings_status CHECK (status IN ('active', 'inactive'))
);

ALTER TABLE premium_quotes
    ADD COLUMN IF NOT EXISTS pricing_schema_id UUID REFERENCES product_pricing_schemas(id),
    ADD COLUMN IF NOT EXISTS schema_version VARCHAR(80),
    ADD COLUMN IF NOT EXISTS adapter_id UUID REFERENCES insurer_api_adapters(id),
    ADD COLUMN IF NOT EXISTS answers JSONB,
    ADD COLUMN IF NOT EXISTS external_request JSONB,
    ADD COLUMN IF NOT EXISTS external_response JSONB;

ALTER TABLE premium_quotes DROP CONSTRAINT IF EXISTS chk_premium_quotes_pricing_mode;

ALTER TABLE premium_quotes
    ADD CONSTRAINT chk_premium_quotes_pricing_mode CHECK (
        pricing_mode IN ('table', 'demo_formula', 'mock_adapter', 'insurer_api', 'local_fallback')
    );

CREATE INDEX IF NOT EXISTS idx_product_pricing_schemas_product
    ON product_pricing_schemas(product_id, scenario, status);

CREATE INDEX IF NOT EXISTS idx_product_pricing_bindings_product
    ON product_pricing_bindings(product_id, status);

INSERT INTO insurer_api_adapters (
    id, insurer_code, adapter_type, adapter_name, config, status
)
VALUES
('41000000-0000-0000-0000-000000000001', 'mock_fosun', 'mock', '复星联合 mock 试算适配器', '{}'::jsonb, 'active'),
('41000000-0000-0000-0000-000000000002', 'mock_zhongan', 'mock', '众安保险 mock 试算适配器', '{}'::jsonb, 'active'),
('41000000-0000-0000-0000-000000000003', 'mock_cpci', 'mock', '太平洋财险 mock 试算适配器', '{}'::jsonb, 'active')
ON CONFLICT (insurer_code) DO UPDATE
SET adapter_type = EXCLUDED.adapter_type,
    adapter_name = EXCLUDED.adapter_name,
    config = EXCLUDED.config,
    status = EXCLUDED.status,
    updated_at = CURRENT_TIMESTAMP;

INSERT INTO product_pricing_schemas (
    id, product_id, scenario, schema_version, schema_json, schema_hash, status, activated_at
)
VALUES
('40000000-0000-0000-0000-000000000001', 2, 'premium_by_coverage', '2026-06-09.v1',
 '{
   "title": "达尔文12号重大疾病保险试算",
   "fields": [
     {"key": "plan_code", "label": "保障计划", "type": "plan_select", "required": true, "options_ref": "plan_options"},
     {"key": "insured.age", "label": "被保人年龄", "type": "integer", "required": true, "min": 0, "max": 35},
     {"key": "insured.gender", "label": "被保人性别", "type": "select", "required": true, "options": [{"value": "male", "label": "男"}, {"value": "female", "label": "女"}]},
     {"key": "coverage.coverage_amount", "label": "基本保险金额", "type": "money", "required": true, "options": [300000, 500000, 1000000]},
     {"key": "coverage.payment_period", "label": "缴费年限", "type": "select", "required": true, "options": [{"value": "10y", "label": "10年"}, {"value": "20y", "label": "20年"}, {"value": "30y", "label": "30年"}]},
     {"key": "coverage.coverage_period", "label": "保障期限", "type": "select", "required": true, "options": [{"value": "lifetime", "label": "终身"}]}
   ],
   "plan_options": [
     {"value": "basic", "label": "基础责任"},
     {"value": "classic", "label": "经典责任"},
     {"value": "premium", "label": "尊享责任"}
   ],
   "rules": []
 }'::jsonb, NULL, 'active', CURRENT_TIMESTAMP),
('40000000-0000-0000-0000-000000000002', 6, 'premium_by_coverage', '2026-06-09.v1',
 '{
   "title": "众安尊享e生百万医疗险2026版试算",
   "fields": [
     {"key": "plan_code", "label": "保障计划", "type": "plan_select", "required": true, "options_ref": "plan_options"},
     {"key": "insured.age", "label": "被保人年龄", "type": "integer", "required": true, "min": 0, "max": 70},
     {"key": "insured.social_security", "label": "是否有社保", "type": "select", "required": true, "options": [{"value": "yes", "label": "有"}, {"value": "no", "label": "无"}]},
     {"key": "coverage.deductible", "label": "免赔额", "type": "money", "required": true, "options": [0, 10000]},
     {"key": "coverage.coverage_amount", "label": "一般医疗保额", "type": "money", "required": true, "options": [1000000, 2000000]}
   ],
   "plan_options": [
     {"value": "standard", "label": "标准版"},
     {"value": "plus", "label": "升级版"}
   ],
   "rules": []
 }'::jsonb, NULL, 'active', CURRENT_TIMESTAMP),
('40000000-0000-0000-0000-000000000003', 10, 'premium_by_coverage', '2026-06-09.v1',
 '{
   "title": "太平洋小蜜蜂6号综合意外险试算",
   "fields": [
     {"key": "plan_code", "label": "保障计划", "type": "plan_select", "required": true, "options_ref": "plan_options"},
     {"key": "insured.age", "label": "被保人年龄", "type": "integer", "required": true, "min": 18, "max": 65},
     {"key": "insured.occupation_class", "label": "承保职业", "type": "select", "required": true, "options": [{"value": "1-4", "label": "1-4类"}, {"value": "5-6", "label": "5-6类"}]},
     {"key": "coverage.coverage_amount", "label": "意外身故/伤残保额", "type": "money", "required": true, "options": [300000, 500000, 1000000]}
   ],
   "plan_options": [
     {"value": "basic", "label": "基础版", "description": "低保费基础保障"},
     {"value": "classic", "label": "经典版", "description": "均衡保障"},
     {"value": "premium", "label": "尊享版", "description": "高额保障"}
   ],
   "rules": []
 }'::jsonb, NULL, 'active', CURRENT_TIMESTAMP)
ON CONFLICT (product_id, scenario, schema_version) DO UPDATE
SET schema_json = EXCLUDED.schema_json,
    schema_hash = EXCLUDED.schema_hash,
    status = EXCLUDED.status,
    activated_at = EXCLUDED.activated_at;

INSERT INTO product_pricing_bindings (
    id, product_id, pricing_schema_id, adapter_id,
    external_product_code, api_code, field_mapping, response_mapping, mock_config, status
)
VALUES
('42000000-0000-0000-0000-000000000001', 2, '40000000-0000-0000-0000-000000000001', '41000000-0000-0000-0000-000000000001',
 'FOSUN_DW12', 'mock_premium_trial_v1',
 '{"plan_code":"packageCode","insured.age":"age","insured.gender":"gender","coverage.coverage_amount":"sumInsured","coverage.payment_period":"paymentPeriod","coverage.coverage_period":"coveragePeriod"}'::jsonb,
 '{}'::jsonb,
 '{"base_premium_by_plan":{"basic":500,"classic":700,"premium":950},"age_factor":[{"min":0,"max":17,"factor":0.8},{"min":18,"max":35,"factor":1.0}],"gender_factor":{"male":1.1,"female":1.0},"coverage_unit":500000,"coverage_factor_enabled":true}'::jsonb,
 'active'),
('42000000-0000-0000-0000-000000000002', 6, '40000000-0000-0000-0000-000000000002', '41000000-0000-0000-0000-000000000002',
 'ZA_ZXES_2026', 'mock_premium_trial_v1',
 '{"plan_code":"packageCode","insured.age":"age","insured.social_security":"hasSocialSecurity","coverage.deductible":"deductible","coverage.coverage_amount":"sumInsured"}'::jsonb,
 '{}'::jsonb,
 '{"base_premium_by_plan":{"standard":300,"plus":460},"age_factor":[{"min":0,"max":30,"factor":1.0},{"min":31,"max":50,"factor":1.6},{"min":51,"max":70,"factor":3.0}],"social_security_factor":{"yes":1.0,"no":1.3},"deductible_factor":{"0":1.5,"10000":1.0},"coverage_unit":1000000,"coverage_factor_enabled":true}'::jsonb,
 'active'),
('42000000-0000-0000-0000-000000000003', 10, '40000000-0000-0000-0000-000000000003', '41000000-0000-0000-0000-000000000003',
 'CPCI_XMF6', 'mock_premium_trial_v1',
 '{"plan_code":"packageCode","insured.age":"age","insured.occupation_class":"occupationClass","coverage.coverage_amount":"sumInsured"}'::jsonb,
 '{}'::jsonb,
 '{"base_premium_by_plan":{"basic":120,"classic":180,"premium":260},"age_factor":[{"min":18,"max":45,"factor":1.0},{"min":46,"max":65,"factor":1.4}],"occupation_factor":{"1-4":1.0,"5-6":1.8},"coverage_unit":500000,"coverage_factor_enabled":true}'::jsonb,
 'active')
ON CONFLICT (id) DO UPDATE
SET pricing_schema_id = EXCLUDED.pricing_schema_id,
    adapter_id = EXCLUDED.adapter_id,
    external_product_code = EXCLUDED.external_product_code,
    api_code = EXCLUDED.api_code,
    field_mapping = EXCLUDED.field_mapping,
    response_mapping = EXCLUDED.response_mapping,
    mock_config = EXCLUDED.mock_config,
    status = EXCLUDED.status,
    updated_at = CURRENT_TIMESTAMP;

COMMENT ON TABLE app_metadata IS '业务服务的数据库元数据与初始化标记';

COMMENT ON COLUMN app_metadata.key IS '元数据键';

COMMENT ON COLUMN app_metadata.value IS '元数据值';

COMMENT ON COLUMN app_metadata.created_at IS '创建时间';

COMMENT ON TABLE rate_table_files IS '从保险公司费率文件抽取的文件级记录';

COMMENT ON COLUMN rate_table_files.id IS '费率文件主键';

COMMENT ON COLUMN rate_table_files.product_id IS '所属产品';

COMMENT ON COLUMN rate_table_files.file_name IS '费率文件名';

COMMENT ON COLUMN rate_table_files.file_path IS '费率文件路径';

COMMENT ON COLUMN rate_table_files.file_hash IS '文件内容哈希';

COMMENT ON COLUMN rate_table_files.parser_version IS '解析器版本';

COMMENT ON COLUMN rate_table_files.status IS '解析和校验状态';

COMMENT ON COLUMN rate_table_files.validation_report IS '结构化校验报告';

COMMENT ON COLUMN rate_table_files.created_at IS '创建时间';

COMMENT ON COLUMN rate_table_files.activated_at IS '启用时间';

COMMENT ON TABLE rate_plans IS '产品费率计划及试算参数定义';

COMMENT ON COLUMN rate_plans.id IS '费率计划主键';

COMMENT ON COLUMN rate_plans.product_id IS '所属产品';

COMMENT ON COLUMN rate_plans.plan_code IS '产品内唯一的计划编码';

COMMENT ON COLUMN rate_plans.plan_name IS '计划展示名称';

COMMENT ON COLUMN rate_plans.rate_type IS '费率计算类型';

COMMENT ON COLUMN rate_plans.currency IS '保费币种';

COMMENT ON COLUMN rate_plans.required_params IS '必填试算参数定义';

COMMENT ON COLUMN rate_plans.optional_params IS '可选试算参数定义';

COMMENT ON COLUMN rate_plans.status IS '计划状态';

COMMENT ON COLUMN rate_plans.created_at IS '创建时间';

COMMENT ON COLUMN rate_plans.updated_at IS '最后更新时间';

COMMENT ON TABLE rate_table_items IS '费率表中的结构化费率明细';

COMMENT ON COLUMN rate_table_items.id IS '费率明细主键';

COMMENT ON COLUMN rate_table_items.rate_file_id IS '来源费率文件';

COMMENT ON COLUMN rate_table_items.product_id IS '所属产品';

COMMENT ON COLUMN rate_table_items.plan_code IS '费率计划编码';

COMMENT ON COLUMN rate_table_items.rate_type IS '费率计算类型';

COMMENT ON COLUMN rate_table_items.age_min IS '适用最小年龄';

COMMENT ON COLUMN rate_table_items.age_max IS '适用最大年龄';

COMMENT ON COLUMN rate_table_items.gender IS '适用性别';

COMMENT ON COLUMN rate_table_items.occupation_class IS '适用职业类别';

COMMENT ON COLUMN rate_table_items.social_security IS '社保条件';

COMMENT ON COLUMN rate_table_items.payment_period IS '缴费期限';

COMMENT ON COLUMN rate_table_items.coverage_period IS '保障期限';

COMMENT ON COLUMN rate_table_items.coverage_amount IS '保险金额';

COMMENT ON COLUMN rate_table_items.deductible IS '免赔额';

COMMENT ON COLUMN rate_table_items.dimensions IS '其他费率维度';

COMMENT ON COLUMN rate_table_items.rate_value IS '费率值';

COMMENT ON COLUMN rate_table_items.premium IS '固定保费值';

COMMENT ON COLUMN rate_table_items.source_page IS '来源页码';

COMMENT ON COLUMN rate_table_items.source_table IS '来源表格名称';

COMMENT ON COLUMN rate_table_items.status IS '费率明细状态';

COMMENT ON COLUMN rate_table_items.created_at IS '创建时间';

COMMENT ON TABLE product_pricing_schemas IS '产品动态保费试算表单定义';

COMMENT ON COLUMN product_pricing_schemas.id IS '试算模板主键';

COMMENT ON COLUMN product_pricing_schemas.product_id IS '所属产品';

COMMENT ON COLUMN product_pricing_schemas.scenario IS '试算业务场景';

COMMENT ON COLUMN product_pricing_schemas.schema_version IS '模板版本';

COMMENT ON COLUMN product_pricing_schemas.schema_json IS '前端动态表单 JSON Schema';

COMMENT ON COLUMN product_pricing_schemas.schema_hash IS '模板内容哈希';

COMMENT ON COLUMN product_pricing_schemas.status IS '模板状态';

COMMENT ON COLUMN product_pricing_schemas.created_at IS '创建时间';

COMMENT ON COLUMN product_pricing_schemas.activated_at IS '启用时间';

COMMENT ON TABLE insurer_api_adapters IS '保险公司保费试算接口适配器配置';

COMMENT ON COLUMN insurer_api_adapters.id IS '适配器主键';

COMMENT ON COLUMN insurer_api_adapters.insurer_code IS '保险公司适配器编码';

COMMENT ON COLUMN insurer_api_adapters.adapter_type IS '适配器类型：mock 或 HTTP';

COMMENT ON COLUMN insurer_api_adapters.adapter_name IS '适配器名称';

COMMENT ON COLUMN insurer_api_adapters.base_url IS '保险公司接口基础地址';

COMMENT ON COLUMN insurer_api_adapters.auth_type IS '接口认证方式';

COMMENT ON COLUMN insurer_api_adapters.config IS '适配器非敏感配置';

COMMENT ON COLUMN insurer_api_adapters.status IS '适配器状态';

COMMENT ON COLUMN insurer_api_adapters.created_at IS '创建时间';

COMMENT ON COLUMN insurer_api_adapters.updated_at IS '最后更新时间';

COMMENT ON TABLE product_pricing_bindings IS '产品、试算模板与保险公司适配器的绑定';

COMMENT ON COLUMN product_pricing_bindings.id IS '绑定主键';

COMMENT ON COLUMN product_pricing_bindings.product_id IS '所属产品';

COMMENT ON COLUMN product_pricing_bindings.pricing_schema_id IS '试算模板主键';

COMMENT ON COLUMN product_pricing_bindings.adapter_id IS '适配器主键';

COMMENT ON COLUMN product_pricing_bindings.external_product_code IS '保险公司外部产品编码';

COMMENT ON COLUMN product_pricing_bindings.api_code IS '保险公司接口编码';

COMMENT ON COLUMN product_pricing_bindings.field_mapping IS '内部字段到外部字段的映射';

COMMENT ON COLUMN product_pricing_bindings.response_mapping IS '外部响应到统一响应的映射';

COMMENT ON COLUMN product_pricing_bindings.mock_config IS '教学 Mock 试算配置';

COMMENT ON COLUMN product_pricing_bindings.status IS '绑定状态';

COMMENT ON COLUMN product_pricing_bindings.created_at IS '创建时间';

COMMENT ON COLUMN product_pricing_bindings.updated_at IS '最后更新时间';

COMMENT ON TABLE premium_quotes IS '单产品保费试算结果';

COMMENT ON COLUMN premium_quotes.id IS '试算结果主键';

COMMENT ON COLUMN premium_quotes.user_id IS '发起试算的用户';

COMMENT ON COLUMN premium_quotes.product_id IS '试算产品';

COMMENT ON COLUMN premium_quotes.request_params IS '原始试算请求参数';

COMMENT ON COLUMN premium_quotes.result IS '统一试算响应';

COMMENT ON COLUMN premium_quotes.total_premium IS '试算年缴保费';

COMMENT ON COLUMN premium_quotes.pricing_mode IS '试算实现方式';

COMMENT ON COLUMN premium_quotes.expires_at IS '试算结果失效时间';

COMMENT ON COLUMN premium_quotes.created_at IS '创建时间';

COMMENT ON COLUMN premium_quotes.pricing_schema_id IS '使用的试算模板';

COMMENT ON COLUMN premium_quotes.schema_version IS '试算模板版本';

COMMENT ON COLUMN premium_quotes.adapter_id IS '使用的保险公司适配器';

COMMENT ON COLUMN premium_quotes.answers IS '用户填写的动态表单答案';

COMMENT ON COLUMN premium_quotes.external_request IS '发送给适配器的请求快照';

COMMENT ON COLUMN premium_quotes.external_response IS '适配器原始响应快照';

COMMENT ON TABLE orders IS '单产品投保流程末端创建的商城订单';

COMMENT ON COLUMN orders.id IS '订单主键';

COMMENT ON COLUMN orders.user_id IS '下单用户';

COMMENT ON COLUMN orders.thread_id IS '下单时关联的客服会话，可为空';

COMMENT ON COLUMN orders.order_number IS '商城订单号';

COMMENT ON COLUMN orders.confirmation_id IS '前端最终确认标识';

COMMENT ON COLUMN orders.idempotency_key IS '防止重复创建订单的幂等键';

COMMENT ON COLUMN orders.idempotency_fingerprint IS '幂等请求内容指纹';

COMMENT ON COLUMN orders.items IS '订单产品和投保信息快照';

COMMENT ON COLUMN orders.quote_ids IS '订单引用的试算结果';

COMMENT ON COLUMN orders.total_premium IS '订单总保费';

COMMENT ON COLUMN orders.recommendation_snapshot IS '下单时的推荐方案快照';

COMMENT ON COLUMN orders.status IS '订单状态';

COMMENT ON COLUMN orders.created_at IS '创建时间';

COMMENT ON COLUMN orders.updated_at IS '最后更新时间';
