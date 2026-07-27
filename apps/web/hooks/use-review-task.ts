import { useQuery } from "@tanstack/react-query";

import { getReviewTask } from "@/lib/api";
import { queryKeys } from "@/lib/query-keys";

export function useReviewTask(id: string) {
  return useQuery({
    queryKey: queryKeys.reviewTask(id),
    queryFn: () => getReviewTask(id),
    enabled: Boolean(id),
  });
}
