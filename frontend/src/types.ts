export type View = "overview" | "report" | "activity";
export type RiskStatus = "open" | "in_progress" | "closed";
export type RiskCategory =
  | "schedule"
  | "cost"
  | "quality"
  | "resource"
  | "technical"
  | "external"
  | "compliance"
  | "scope"
  | "other";
export type Priority = "P1" | "P2" | "P3" | "P4";
export type AiEngine = "claude" | "local";

export interface LabelPair {
  zh: string;
  en: string;
}

export interface Risk {
  id: number;
  risk_code: string;
  title_zh: string;
  title_en: string;
  description_zh: string;
  description_en: string;
  category: RiskCategory;
  category_label: LabelPair;
  owner: string;
  status: RiskStatus;
  status_label: LabelPair;
  likelihood: number;
  impact: number;
  score: number;
  priority: Priority;
  mitigation_zh: string;
  mitigation_en: string;
  due_date: string | null;
  tags: string[];
  source: string;
  ai_summary_zh?: string;
  ai_summary_en?: string;
  ai_rationale_zh?: string;
  ai_rationale_en?: string;
  ai_analyzed_at?: string | null;
  ai_model?: string | null;
  closed_at?: string | null;
  revision: number;
  created_at: string;
  updated_at: string;
  high_impact: boolean;
  has_ai: boolean;
}

export interface RiskSummary {
  total: number;
  active: number;
  open: number;
  in_progress: number;
  closed: number;
  high_impact: number;
  p1_active: number;
  by_status: Record<RiskStatus, number>;
  by_category: Record<RiskCategory, number>;
}

export interface RiskListResponse {
  items: Risk[];
  summary: RiskSummary;
  total: number;
}

export interface AiStatus {
  configured: boolean;
  model: string;
  mode: "claude" | "local";
  base_url: string;
}

export interface LastReport {
  id: number;
  report_code: string;
  generated_at: string;
  formats: string[];
  created_by: string;
  is_baseline: boolean;
  risk_count: number;
  high_impact_count: number;
}

export interface SystemStatus {
  app: { name: string; version: string };
  ai: AiStatus;
  storage: {
    ai_configured: boolean;
    ai_model: string;
    ai_base_url: string;
    storage: string;
    db_file: string;
    export_dir: string;
  };
  summary: RiskSummary;
  last_report: LastReport | null;
  frontend_built: boolean;
  demo_seeded: boolean;
}

export interface WorkspaceSettings {
  project_name_zh: string;
  project_name_en: string;
  report_title_zh: string;
  report_title_en: string;
  prepared_by: string;
}

export interface AiAnalysis {
  engine: AiEngine;
  model: string | null;
  category: RiskCategory;
  suggested_impact: number;
  suggested_likelihood: number;
  score: number;
  priority: Priority;
  confidence: number;
  title_en: string;
  description_en: string;
  suggestion_zh: string;
  suggestion_en: string;
  summary_zh: string;
  summary_en: string;
  rationale_zh: string;
  rationale_en: string;
  generated_at: string;
  fallback_reason: string | null;
  requested_at?: string;
}

export interface HistoryItem {
  id: number;
  timestamp: string;
  entity_type: string;
  entity_id: string | null;
  action: string;
  actor: string;
  summary_zh: string;
  summary_en: string;
  before: Record<string, unknown> | null;
  after: Record<string, unknown> | null;
  metadata: Record<string, unknown> | null;
}

export interface ActivityResponse {
  items: HistoryItem[];
  has_more: boolean;
  next_before_id: number | null;
}

export interface SimilarMatch {
  id: number;
  risk_code: string;
  title_zh: string;
  title_en: string;
  status: RiskStatus;
  confidence: number;
}

export interface ImportOutcome {
  row_number: number;
  action: "created" | "updated" | "skipped";
  risk_id?: number;
  risk_code: string;
  title: string;
  message: string;
  confidence?: number | null;
  matched_code?: string | null;
}

export interface ImportErrorRow {
  row_number: number;
  error: string;
}

export interface ImportResult {
  summary: {
    file_name: string;
    mode: string;
    total_rows: number;
    created: number;
    updated: number;
    skipped: number;
    failed: number;
    auto_analyzed: number;
    unknown_headers: string[];
  };
  outcomes: ImportOutcome[];
  errors: ImportErrorRow[];
}

export interface ReportRisk {
  id: number;
  risk_code: string;
  title_zh: string;
  title_en: string;
  description_zh: string;
  description_en: string;
  category: RiskCategory;
  category_zh: string;
  category_en: string;
  owner: string;
  status: RiskStatus;
  status_zh: string;
  status_en: string;
  likelihood: number;
  likelihood_zh: string;
  likelihood_en: string;
  impact: number;
  impact_zh: string;
  impact_en: string;
  score: number;
  priority: Priority;
  mitigation_zh: string;
  mitigation_en: string;
  due_date: string | null;
  tags: string[];
  high_impact: boolean;
  revision: number;
  created_at: string;
  updated_at: string;
  updated_at_display: string;
}

export interface ReportChangeItem {
  id: number;
  risk_code: string;
  title_zh: string;
  title_en: string;
  status: RiskStatus;
  status_zh: string;
  status_en: string;
  previous_status: RiskStatus | null;
  previous_status_zh: string | null;
  previous_status_en: string | null;
  impact: number;
  score: number;
  priority: Priority;
  revision: number;
  previous_revision: number | null;
  reopened: boolean;
}

export interface ReportPreview {
  schema_version: string;
  meta: {
    report_code: string | null;
    generated_at: string;
    generated_at_display: string;
    date: string;
    project_name_zh: string;
    project_name_en: string;
    report_title_zh: string;
    report_title_en: string;
    prepared_by: string;
    scope_zh: string;
    scope_en: string;
    include_closed: boolean;
  };
  summary: RiskSummary & {
    by_category_detail: Array<{
      category: RiskCategory;
      zh: string;
      en: string;
      count: number;
    }>;
    priority_order: Priority[];
  };
  executive_summary: { zh: string; en: string };
  highlights: ReportRisk[];
  changes: {
    has_previous: boolean;
    previous: {
      report_code: string;
      generated_at: string;
      generated_at_display: string;
    } | null;
    new: ReportChangeItem[];
    updated: ReportChangeItem[];
    resolved: ReportChangeItem[];
    counts: { new: number; updated: number; resolved: number; total: number };
  };
  risks: ReportRisk[];
  definitions: { score: string; priority: string; high_impact: string };
  markdown: string;
}

export interface ReportHistoryItem {
  id: number;
  report_code: string;
  generated_at: string;
  formats: string;
  filters: Record<string, unknown>;
  risk_count: number;
  high_impact_count: number;
  active_count: number;
  closed_count: number;
  summary_zh: string;
  summary_en: string;
  file_paths: Record<string, string>;
  format_list: string[];
  created_by: string;
  is_baseline: boolean;
}

export interface ReportHistoryResponse {
  items: ReportHistoryItem[];
}

export type ExportFormat = "all" | "pdf" | "md" | "json";

export type RiskPayload = Omit<
  Risk,
  | "id"
  | "risk_code"
  | "score"
  | "priority"
  | "status_label"
  | "category_label"
  | "high_impact"
  | "has_ai"
  | "revision"
  | "created_at"
  | "updated_at"
  | "closed_at"
  | "source"
  | "ai_model"
  | "ai_summary_zh"
  | "ai_summary_en"
  | "ai_rationale_zh"
  | "ai_rationale_en"
  | "ai_analyzed_at"
> & {
  title_zh: string;
  title_en: string;
  description_zh: string;
  description_en: string;
  category: RiskCategory;
  owner: string;
  status: RiskStatus;
  likelihood: number;
  impact: number;
  mitigation_zh: string;
  mitigation_en: string;
  due_date: string | null;
  tags: string[];
};