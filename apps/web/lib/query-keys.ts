import type { ListDocsParams, ListReviewTasksParams } from "@/lib/api";

export const queryKeys = {
  docs: (params: ListDocsParams) => ["docs", params] as const,
  reviewTasks: (params: ListReviewTasksParams) => ["review-tasks", params] as const,
  reviewTask: (id: string) => ["review-tasks", id] as const,
};
