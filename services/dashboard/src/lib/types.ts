export type ReviewStatus = "pending" | "running" | "completed" | "failed";

export type Severity = "info" | "low" | "medium" | "high" | "critical";

export interface ReviewSummary {
  id: string;
  repo_owner: string;
  repo_name: string;
  pr_number: number;
  commit_sha: string;
  status: ReviewStatus;
  model: string | null;
  summary: string | null;
  total_tokens: number | null;
  latency_ms: number | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
  finding_count: number;
}

export interface Finding {
  id: string;
  file_path: string;
  diff_position: number | null;
  line_start: number | null;
  line_end: number | null;
  severity: Severity;
  category: string | null;
  title: string;
  description: string | null;
  suggestion: string | null;
  confidence: number | null;
  is_resolved: boolean;
  created_at: string;
}

export interface ReviewDetail extends ReviewSummary {
  findings: Finding[];
}

export type EvalRunStatus = "pending" | "running" | "completed" | "failed";

export interface EvalRun {
  id: string;
  name: string;
  model: string;
  git_sha: string | null;
  status: EvalRunStatus;
  notes: string | null;
  precision: number | null;
  recall: number | null;
  f1: number | null;
  avg_cost_usd: number | null;
  avg_latency_ms: number | null;
  total_tokens: number | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
}
