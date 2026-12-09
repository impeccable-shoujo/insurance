export type InsuranceCategory = 'medical' | 'critical_illness' | 'life' | 'accident';

export interface Product {
  id: number;
  name: string;
  clause_name: string;
  category: InsuranceCategory;
  insurer: string;
  image_url: string | null;
  description: string;
  min_premium: number;
  max_premium: number | null;
  target_group: string;
  highlights: string[];
  status: string;
}

export interface UserSummary {
  id: number;
  username: string;
  email: string;
  displayName: string | null;
}

export interface BackendUser {
  id: number;
  username: string;
  email: string;
  display_name?: string | null;
}

export interface AuthSession {
  user: UserSummary;
}

export interface ChatThread {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
  id?: string;
  complianceRules?: string[];
  additionalInfo?: AdditionalInfo[];
  additional_info?: unknown;
}

export interface ChatHistory {
  thread_id: string;
  messages: ChatMessage[];
  interrupt: PlanInterrupt | null;
  additional_info?: unknown;
}

export interface PlanInterrupt {
  plan: unknown;
  confirm_info: string;
  action: Array<'approve' | 'reject'>;
}

export interface ClauseSource {
  source_id: string;
  clause_name?: string | null;
  document_name?: string | null;
  section_path?: string | string[] | null;
  clause_no?: string | null;
  page_start?: number | null;
  page_end?: number | null;
  content?: string | null;
  score?: number | null;
  [key: string]: unknown;
}

export interface AdditionalProduct {
  id?: number | string;
  plan_id?: string | null;
  product_id?: number | string;
  name?: string;
  product_name?: string;
  category?: string;
  image_url?: string | null;
  description?: string | null;
  min_premium?: number | string | null;
  annual_premium_budget?: number | string | null;
  target_group?: string | null;
  highlights?: string[];
  recommendation_reason?: string | null;
  reason?: string | null;
  status?: string | null;
  [key: string]: unknown;
}

export interface AdditionalPolicy {
  id?: string;
  policy_number?: string | null;
  application_no?: string | null;
  status?: string | null;
  effective_at?: string | null;
  expires_at?: string | null;
  holder_name?: string | null;
  insured_name?: string | null;
  insured_id_no_masked?: string | null;
  insured_phone?: string | null;
  coverage_amount?: number | string | null;
  premium_amount?: number | string | null;
  payment_frequency?: string | null;
  product_id?: number | string;
  product?: AdditionalProduct;
  coverage_snapshot?: Record<string, unknown> | null;
  policy_snapshot?: Record<string, unknown> | null;
  [key: string]: unknown;
}

export type AdditionalInfo =
  | { type: 'clause_sources'; sources: ClauseSource[] }
  | { type: 'products'; title: string; products: AdditionalProduct[] }
  | { type: 'policies'; title: string; policies: AdditionalPolicy[] };

export type ClaimType = 'medical' | 'accident' | 'critical_illness' | 'life';

export type FeedbackRating = 'up' | 'down';

export interface FeedbackSummary {
  message_id: string;
  rating: FeedbackRating;
}

export interface ClaimPolicy {
  id: string;
  policy_number: string;
  product_id: number;
  status: string;
  effective_at: string;
  expires_at: string | null;
}

export interface ClaimRecord {
  id: string;
  claim_number: string | null;
  policy_id: string | null;
  product_id: number | null;
  claim_type: string;
  amount: number | string | null;
  description: string | null;
  status: string;
  submitted_at: string;
  updated_at: string;
}

export interface ClaimSubmitPayload {
  policy_id: string;
  claim_type: ClaimType;
  amount?: number | null;
  description?: string;
}

export interface InsurancePlanItem {
  id: string;
  product_id: number;
  priority: number;
  recommendation_reason?: string | null;
  annual_premium_budget?: number | string | null;
  status: string;
}

export interface InsurancePlan {
  id: string;
  plan_name: string;
  summary?: string | null;
  insured_profile: Record<string, unknown>;
  annual_premium_budget?: number | string | null;
  status: string;
  created_at: string;
  updated_at: string;
  items: InsurancePlanItem[];
}

export interface MarkInsuredResponse {
  plan_id: string;
  item_id: string;
  item_status: string;
  plan_status: string;
}
