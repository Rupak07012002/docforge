export type DocStatus = "unreviewed" | "needs_review" | "drifted" | "healthy";

export interface DocHealth {
  id: string;
  path: string;
  title: string | null;
  doc_type: string;
  source_artifact_id: string;
  source_uri: string;
  health_score: number | null;
  status: DocStatus;
  last_verified_at: string | null;
  updated_at: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export type ReviewTaskStatus = "pending" | "running" | "succeeded" | "failed";
export type ReviewDecision = "pending" | "approved" | "changes_requested" | "rejected";
export type ReviewTaskType = "generate_doc" | "update_doc" | "drift_flag" | "ingest_github_repo";

export interface EvalResult {
  passed: boolean;
  faithfulness: number;
  coverage: number;
  clarity: number;
  rationale: string;
  citations_ok: boolean;
  links_ok: boolean;
  missing_citation_claims: string[];
  broken_links: string[];
  failing_reasons: string[];
}

export interface ReviewTaskSummary {
  id: string;
  task_type: ReviewTaskType;
  status: ReviewTaskStatus;
  review_decision: ReviewDecision;
  doc_id: string | null;
  doc_path: string | null;
  result: Partial<EvalResult> | Record<string, unknown> | null;
  created_at: string;
  completed_at: string | null;
}

export interface CitationInfo {
  source_uri: string;
  doc_path: string;
  symbol_name: string | null;
  locator: string;
}

export interface SectionInfo {
  title: string | null;
  content: string;
  citations: CitationInfo[];
}

export interface DocSnapshot {
  id: string;
  path: string;
  title: string | null;
  sections: SectionInfo[];
}

export interface ReviewTaskDetail {
  id: string;
  task_type: ReviewTaskType;
  status: ReviewTaskStatus;
  review_decision: ReviewDecision;
  decided_at: string | null;
  reviewer_note: string | null;
  payload: Record<string, unknown>;
  result: Partial<EvalResult> | Record<string, unknown> | null;
  doc: DocSnapshot | null;
  original_doc: DocSnapshot | null;
  created_at: string;
  completed_at: string | null;
}

export interface SearchCitation {
  source_uri: string;
  doc_path: string;
  symbol_name: string | null;
  start_line: number | null;
  end_line: number | null;
  locator: string;
}

export interface SearchResult {
  chunk_id: string;
  doc_id: string;
  content: string;
  chunk_type: string;
  symbol_name: string | null;
  score: number;
  semantic_rank: number | null;
  fulltext_rank: number | null;
  citation: SearchCitation;
}
