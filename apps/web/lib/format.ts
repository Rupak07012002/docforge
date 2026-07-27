import type { DocStatus, ReviewDecision, ReviewTaskStatus } from "@/lib/types";

export function formatHealthScore(score: number | null): string {
  if (score === null) return "—";
  return `${Math.round(score * 100)}%`;
}

export const DOC_STATUS_LABEL: Record<DocStatus, string> = {
  healthy: "Healthy",
  needs_review: "Needs review",
  drifted: "Drifted",
  unreviewed: "Unreviewed",
};

export const DOC_STATUS_BADGE_VARIANT: Record<DocStatus, "success" | "warning" | "destructive" | "secondary"> = {
  healthy: "success",
  needs_review: "warning",
  drifted: "destructive",
  unreviewed: "secondary",
};

export const REVIEW_DECISION_LABEL: Record<ReviewDecision, string> = {
  pending: "Pending",
  approved: "Approved",
  changes_requested: "Changes requested",
  rejected: "Rejected",
};

export const REVIEW_DECISION_BADGE_VARIANT: Record<
  ReviewDecision,
  "success" | "warning" | "destructive" | "secondary"
> = {
  pending: "secondary",
  approved: "success",
  changes_requested: "warning",
  rejected: "destructive",
};

export const TASK_STATUS_LABEL: Record<ReviewTaskStatus, string> = {
  pending: "Pending",
  running: "Running",
  succeeded: "Succeeded",
  failed: "Failed",
};

export function formatTaskType(taskType: string): string {
  switch (taskType) {
    case "generate_doc":
      return "Generated doc";
    case "update_doc":
      return "Proposed update";
    case "drift_flag":
      return "Drift flag";
    case "ingest_github_repo":
      return "Ingestion";
    default:
      return taskType;
  }
}
