import type { Metadata } from "next";

import { ReviewQueueList } from "@/components/review/review-queue-list";

export const metadata: Metadata = {
  title: "Review queue — docforge",
};

export default function ReviewPage() {
  return (
    <div className="mx-auto max-w-4xl space-y-6 px-4 py-8 sm:px-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Review queue</h1>
        <p className="text-sm text-muted-foreground">
          Drafted docs, proposed updates, and drift flags awaiting a decision.
        </p>
      </div>
      <ReviewQueueList />
    </div>
  );
}
