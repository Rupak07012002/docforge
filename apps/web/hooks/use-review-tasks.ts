import { useQuery } from "@tanstack/react-query";

import { listReviewTasks, type ListReviewTasksParams } from "@/lib/api";
import { queryKeys } from "@/lib/query-keys";

interface UseReviewTasksOptions {
  /** Poll on this interval (ms) so newly-flagged items surface without a manual refresh. */
  refetchInterval?: number;
}

export function useReviewTasks(params: ListReviewTasksParams, options: UseReviewTasksOptions = {}) {
  return useQuery({
    queryKey: queryKeys.reviewTasks(params),
    queryFn: () => listReviewTasks(params),
    placeholderData: (previousData) => previousData,
    refetchInterval: options.refetchInterval,
  });
}
