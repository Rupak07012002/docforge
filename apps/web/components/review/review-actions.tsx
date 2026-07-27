"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Textarea } from "@/components/ui/textarea";
import { useReviewDecision } from "@/hooks/use-review-decision";
import { REVIEW_DECISION_LABEL } from "@/lib/format";
import type { ReviewDecision } from "@/lib/types";

type NoteDecision = Extract<ReviewDecision, "changes_requested" | "rejected">;

export function ReviewActions({
  taskId,
  currentDecision,
}: {
  taskId: string;
  currentDecision: ReviewDecision;
}) {
  const mutation = useReviewDecision();
  const [noteDialog, setNoteDialog] = useState<NoteDecision | null>(null);
  const [note, setNote] = useState("");

  function handleApprove() {
    mutation.mutate({ id: taskId, decision: "approved" });
  }

  function openNoteDialog(decision: NoteDecision) {
    setNote("");
    setNoteDialog(decision);
  }

  function submitNoteDialog() {
    if (!noteDialog) return;
    mutation.mutate({ id: taskId, decision: noteDialog, note: note.trim() || undefined });
    setNoteDialog(null);
  }

  const isPending = mutation.isPending;

  return (
    <div className="flex flex-col items-start gap-2">
      <div className="flex flex-wrap gap-2">
        <Button onClick={handleApprove} disabled={isPending} aria-label="Approve this draft">
          Approve
        </Button>
        <Button
          type="button"
          variant="outline"
          onClick={() => openNoteDialog("changes_requested")}
          disabled={isPending}
        >
          Request changes
        </Button>
        <Button
          type="button"
          variant="destructive"
          onClick={() => openNoteDialog("rejected")}
          disabled={isPending}
        >
          Reject
        </Button>
      </div>

      {currentDecision !== "pending" && (
        <p className="text-sm text-muted-foreground" role="status">
          Current decision: {REVIEW_DECISION_LABEL[currentDecision]}
        </p>
      )}

      <Dialog open={noteDialog !== null} onOpenChange={(open) => !open && setNoteDialog(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{noteDialog === "rejected" ? "Reject draft" : "Request changes"}</DialogTitle>
            <DialogDescription>
              Add an optional note explaining why — it&apos;s stored on the review task for context.
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-2">
            <label htmlFor="reviewer-note" className="sr-only">
              Reviewer note
            </label>
            <Textarea
              id="reviewer-note"
              value={note}
              onChange={(event) => setNote(event.target.value)}
              placeholder="What needs to change?"
              rows={4}
            />
          </div>
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => setNoteDialog(null)}>
              Cancel
            </Button>
            <Button
              type="button"
              variant={noteDialog === "rejected" ? "destructive" : "default"}
              onClick={submitNoteDialog}
            >
              {noteDialog === "rejected" ? "Reject" : "Request changes"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
