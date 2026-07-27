"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";

import { decideReviewTask } from "@/lib/api";
import type { PaginatedResponse, ReviewDecision, ReviewTaskDetail, ReviewTaskSummary } from "@/lib/types";

interface DecisionVariables {
  id: string;
  decision: ReviewDecision;
  note?: string;
}

interface DecisionContext {
  previousLists: [readonly unknown[], unknown][];
  previousDetail: ReviewTaskDetail | undefined;
}

const DECISION_LABEL: Record<ReviewDecision, string> = {
  pending: "Marked pending",
  approved: "Approved",
  rejected: "Rejected",
  changes_requested: "Changes requested",
};

export function useReviewDecision() {
  const queryClient = useQueryClient();

  return useMutation<ReviewTaskSummary, Error, DecisionVariables, DecisionContext>({
    mutationFn: ({ id, decision, note }) => decideReviewTask(id, decision, note),

    onMutate: async ({ id, decision }) => {
      await queryClient.cancelQueries({ queryKey: ["review-tasks"] });

      const previousLists =
        queryClient.getQueriesData<PaginatedResponse<ReviewTaskSummary>>({ queryKey: ["review-tasks"] });
      const previousDetail = queryClient.getQueryData<ReviewTaskDetail>(["review-tasks", id]);

      // Matches both list caches (shape {items, total, ...}) and the single
      // detail cache for `id` (shape ReviewTaskDetail) - the Array.isArray
      // guard is what keeps this safe against the detail cache's shape.
      queryClient.setQueriesData<PaginatedResponse<ReviewTaskSummary>>(
        { queryKey: ["review-tasks"] },
        (old) => {
          if (!old || !Array.isArray(old.items)) return old;
          return {
            ...old,
            items: old.items.map((item) =>
              item.id === id ? { ...item, review_decision: decision } : item,
            ),
          };
        },
      );

      queryClient.setQueryData<ReviewTaskDetail>(["review-tasks", id], (old) =>
        old ? { ...old, review_decision: decision, decided_at: new Date().toISOString() } : old,
      );

      return { previousLists, previousDetail };
    },

    onError: (_error, variables, context) => {
      context?.previousLists.forEach(([key, data]) => {
        queryClient.setQueryData(key, data);
      });
      if (context?.previousDetail) {
        queryClient.setQueryData(["review-tasks", variables.id], context.previousDetail);
      }
      toast.error("Couldn't save that decision — reverted.");
    },

    onSuccess: (_data, variables) => {
      toast.success(DECISION_LABEL[variables.decision]);
    },

    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: ["review-tasks"] });
    },
  });
}
