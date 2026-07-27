"use client";

import { MarkdownDiffView } from "@/components/review/markdown-diff-view";
import { ReviewActions } from "@/components/review/review-actions";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useReviewTask } from "@/hooks/use-review-task";
import { REVIEW_DECISION_BADGE_VARIANT, REVIEW_DECISION_LABEL, formatTaskType } from "@/lib/format";
import type { DocSnapshot } from "@/lib/types";

function renderDoc(doc: DocSnapshot | null): string {
  if (!doc) return "";
  return doc.sections.map((s) => `## ${s.title ?? "Untitled section"}\n\n${s.content}`).join("\n\n");
}

function num(value: unknown): number | null {
  return typeof value === "number" ? value : null;
}
function str(value: unknown): string | null {
  return typeof value === "string" ? value : null;
}
function strArray(value: unknown): string[] {
  return Array.isArray(value) ? value.filter((v): v is string => typeof v === "string") : [];
}

export function ReviewDetail({ taskId }: { taskId: string }) {
  const { data: task, isLoading, isError } = useReviewTask(taskId);

  if (isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-8 w-1/3" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }

  if (isError || !task) {
    return (
      <p className="rounded-md border border-destructive/30 bg-destructive/5 p-4 text-sm text-destructive">
        Couldn&apos;t load this review task.
      </p>
    );
  }

  const result = (task.result ?? {}) as Record<string, unknown>;
  const failingReasons = strArray(result.failing_reasons);
  const rationale = str(result.rationale);
  const driftVerdict = str(result.verdict);
  const driftConfidence = num(result.confidence);
  const hasProposedContent = task.task_type !== "drift_flag" && task.doc !== null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-2xl font-semibold tracking-tight">{formatTaskType(task.task_type)}</h1>
            <Badge variant={REVIEW_DECISION_BADGE_VARIANT[task.review_decision]}>
              {REVIEW_DECISION_LABEL[task.review_decision]}
            </Badge>
          </div>
          <p className="text-sm text-muted-foreground">
            {task.doc?.path ?? str(task.payload.repo_url) ?? "—"}
          </p>
        </div>
        <ReviewActions taskId={task.id} currentDecision={task.review_decision} />
      </div>

      {task.reviewer_note && (
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">Reviewer note</CardTitle>
          </CardHeader>
          <CardContent className="text-sm">{task.reviewer_note}</CardContent>
        </Card>
      )}

      {(num(result.faithfulness) !== null || driftVerdict !== null) && (
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">Evaluation</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            <div className="flex flex-wrap gap-6">
              <Metric label="Faithfulness" value={num(result.faithfulness)} />
              <Metric label="Coverage" value={num(result.coverage)} />
              <Metric label="Clarity" value={num(result.clarity)} />
            </div>
            {rationale && <p className="text-muted-foreground">{rationale}</p>}
            {failingReasons.length > 0 && (
              <div>
                <p className="font-medium text-destructive">Failing reasons</p>
                <ul className="list-inside list-disc text-muted-foreground">
                  {failingReasons.map((reason, i) => (
                    <li key={i}>{reason}</li>
                  ))}
                </ul>
              </div>
            )}
            {driftVerdict && (
              <p>
                Drift verdict: <span className="font-medium">{driftVerdict}</span>
                {driftConfidence !== null && ` (confidence ${Math.round(driftConfidence * 100)}%)`}
              </p>
            )}
          </CardContent>
        </Card>
      )}

      {hasProposedContent ? (
        <div>
          <h2 className="mb-2 text-lg font-medium">
            {task.original_doc ? "Proposed changes" : "Drafted content"}
          </h2>
          <MarkdownDiffView
            original={renderDoc(task.original_doc)}
            modified={renderDoc(task.doc)}
            originalLabel={task.original_doc ? "Current" : "(nothing yet)"}
            modifiedLabel="Proposed"
          />
          <details className="mt-2">
            <summary className="cursor-pointer text-sm text-muted-foreground">
              View proposed content as plain text
            </summary>
            <pre className="mt-2 max-h-96 overflow-auto whitespace-pre-wrap rounded-md border bg-muted/30 p-3 text-xs">
              {renderDoc(task.doc)}
            </pre>
          </details>
        </div>
      ) : (
        task.doc && (
          <div>
            <h2 className="mb-2 text-lg font-medium">Flagged content</h2>
            <p className="mb-2 text-sm text-muted-foreground">
              No reconciliation has been proposed yet for this drift flag.
            </p>
            <pre className="max-h-96 overflow-auto whitespace-pre-wrap rounded-md border bg-muted/30 p-3 text-sm">
              {renderDoc(task.doc)}
            </pre>
          </div>
        )
      )}

      {task.doc && task.doc.sections.some((s) => s.citations.length > 0) && (
        <div>
          <h2 className="mb-2 text-lg font-medium">Source citations</h2>
          <ul className="space-y-3">
            {task.doc.sections
              .filter((s) => s.citations.length > 0)
              .map((section, i) => (
                <li key={i}>
                  <p className="text-sm font-medium">{section.title ?? "Untitled section"}</p>
                  <ul className="mt-1 space-y-1">
                    {section.citations.map((citation, j) => (
                      <li key={j} className="text-sm text-muted-foreground">
                        <span className="font-mono text-xs">{citation.locator}</span>
                        {citation.symbol_name && <> — {citation.symbol_name}</>}
                      </li>
                    ))}
                  </ul>
                </li>
              ))}
          </ul>
        </div>
      )}
    </div>
  );
}

function Metric({ label, value }: { label: string; value: number | null }) {
  if (value === null) return null;
  return (
    <div>
      <div className="text-xs text-muted-foreground">{label}</div>
      <div className="text-lg font-semibold">{Math.round(value * 100)}%</div>
    </div>
  );
}
