import { useQuery } from "@tanstack/react-query";

import { listDocs, type ListDocsParams } from "@/lib/api";
import { queryKeys } from "@/lib/query-keys";

// Webhook-triggered drift detection can flip a doc's status to "drifted"
// between manual refreshes - poll so that shows up near-real-time.
const POLL_INTERVAL_MS = 5000;

export function useDocs(params: ListDocsParams) {
  return useQuery({
    queryKey: queryKeys.docs(params),
    queryFn: () => listDocs(params),
    placeholderData: (previousData) => previousData,
    refetchInterval: POLL_INTERVAL_MS,
  });
}
