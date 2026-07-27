"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";

import { RelativeTime } from "@/components/relative-time";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { useReviewTasks } from "@/hooks/use-review-tasks";
import { REVIEW_DECISION_BADGE_VARIANT, REVIEW_DECISION_LABEL, formatTaskType } from "@/lib/format";
import type { ReviewDecision } from "@/lib/types";

const PAGE_SIZE = 20;
// Webhook-triggered drift flags / update proposals land here as new
// review_task rows - poll so they show up without a manual refresh.
const POLL_INTERVAL_MS = 5000;

const DECISION_OPTIONS: { value: ReviewDecision | "all"; label: string }[] = [
  { value: "pending", label: "Pending" },
  { value: "all", label: "All" },
  { value: "approved", label: "Approved" },
  { value: "changes_requested", label: "Changes requested" },
  { value: "rejected", label: "Rejected" },
];

export function ReviewQueueList() {
  const [decision, setDecision] = useState<string>("pending");
  const [page, setPage] = useState(1);

  const { data, isLoading, isError, isFetching } = useReviewTasks(
    {
      decision: decision === "all" ? undefined : (decision as ReviewDecision),
      page,
      page_size: PAGE_SIZE,
    },
    { refetchInterval: POLL_INTERVAL_MS },
  );

  // Surfaces new flags "live": only compares totals across consecutive
  // polls of the *same* pending/page-1 view, so switching filters never
  // fires a false toast.
  const previousRef = useRef<{ key: string; total: number } | null>(null);
  useEffect(() => {
    if (!data) return;
    const key = `${decision}:${page}`;
    const previous = previousRef.current;

    if (decision === "pending" && page === 1 && previous?.key === key && data.total > previous.total) {
      const newCount = data.total - previous.total;
      toast.info(`${newCount} new item${newCount === 1 ? "" : "s"} need review`, {
        description: "The review queue just updated.",
      });
    }

    previousRef.current = { key, total: data.total };
  }, [data, decision, page]);

  const totalPages = data ? Math.max(1, Math.ceil(data.total / PAGE_SIZE)) : 1;

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2">
        <label htmlFor="decision-filter" className="text-sm text-muted-foreground">
          Decision
        </label>
        <Select
          value={decision}
          onValueChange={(value) => {
            setDecision(value);
            setPage(1);
          }}
        >
          <SelectTrigger id="decision-filter" className="w-[190px]">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {DECISION_OPTIONS.map((option) => (
              <SelectItem key={option.value} value={option.value}>
                {option.label}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      {isLoading && (
        <ul className="space-y-2">
          {Array.from({ length: 4 }).map((_, i) => (
            <li key={i}>
              <Skeleton className="h-16 w-full" />
            </li>
          ))}
        </ul>
      )}

      {isError && (
        <p className="rounded-md border border-destructive/30 bg-destructive/5 p-4 text-sm text-destructive">
          Couldn&apos;t load the review queue. Is the API running?
        </p>
      )}

      {!isLoading && !isError && data?.items.length === 0 && (
        <p className="rounded-md border border-dashed p-8 text-center text-sm text-muted-foreground">
          Nothing here — the queue is clear.
        </p>
      )}

      {!isLoading && data && data.items.length > 0 && (
        <ul className="space-y-2">
          {data.items.map((task) => (
            <li key={task.id}>
              <Link
                href={`/review/${task.id}`}
                className="flex flex-col gap-2 rounded-md border p-4 transition-colors hover:bg-muted/50 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-medium">{formatTaskType(task.task_type)}</span>
                    <Badge variant={REVIEW_DECISION_BADGE_VARIANT[task.review_decision]}>
                      {REVIEW_DECISION_LABEL[task.review_decision]}
                    </Badge>
                  </div>
                  <p className="truncate text-sm text-muted-foreground">{task.doc_path ?? "No doc"}</p>
                </div>
                <div className="whitespace-nowrap text-sm text-muted-foreground">
                  <RelativeTime value={task.created_at} />
                </div>
              </Link>
            </li>
          ))}
        </ul>
      )}

      <div className="flex items-center justify-between text-sm text-muted-foreground" aria-live="polite">
        <span>
          {data ? `${data.total} task${data.total === 1 ? "" : "s"}` : ""}
          {isFetching && !isLoading ? " · updating…" : ""}
        </span>
        <div className="flex items-center gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            disabled={page <= 1}
          >
            Previous
          </Button>
          <span>
            Page {page} of {totalPages}
          </span>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
            disabled={page >= totalPages}
          >
            Next
          </Button>
        </div>
      </div>
    </div>
  );
}
