"use client";

import { useEffect, useRef, useState } from "react";
import { markdown } from "@codemirror/lang-markdown";
import { MergeView, unifiedMergeView } from "@codemirror/merge";
import { EditorState } from "@codemirror/state";
import { EditorView } from "@codemirror/view";

interface MarkdownDiffViewProps {
  original: string;
  modified: string;
  originalLabel?: string;
  modifiedLabel?: string;
}

/** Below this width, a side-by-side merge view doesn't have room to breathe
 * - fall back to a single-pane unified diff instead. */
const NARROW_BREAKPOINT_PX = 640;

function useIsNarrow(breakpointPx: number): boolean {
  const [isNarrow, setIsNarrow] = useState(false);

  useEffect(() => {
    const query = window.matchMedia(`(max-width: ${breakpointPx - 1}px)`);
    const update = () => setIsNarrow(query.matches);
    update();
    query.addEventListener("change", update);
    return () => query.removeEventListener("change", update);
  }, [breakpointPx]);

  return isNarrow;
}

export function MarkdownDiffView({
  original,
  modified,
  originalLabel = "Current",
  modifiedLabel = "Proposed",
}: MarkdownDiffViewProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const isNarrow = useIsNarrow(NARROW_BREAKPOINT_PX);

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;
    container.innerHTML = "";

    const readOnly = [
      markdown(),
      EditorView.editable.of(false),
      EditorState.readOnly.of(true),
      EditorView.lineWrapping,
    ];

    if (isNarrow) {
      const view = new EditorView({
        state: EditorState.create({
          doc: modified,
          extensions: [...readOnly, unifiedMergeView({ original, highlightChanges: true, gutter: true })],
        }),
        parent: container,
      });
      return () => view.destroy();
    }

    const mergeView = new MergeView({
      a: { doc: original, extensions: readOnly },
      b: { doc: modified, extensions: readOnly },
      parent: container,
      highlightChanges: true,
      gutter: true,
    });
    return () => mergeView.destroy();
  }, [original, modified, isNarrow]);

  return (
    <div>
      {!isNarrow && (
        <div className="mb-1 grid grid-cols-2 gap-2 text-xs font-medium text-muted-foreground">
          <span>{originalLabel}</span>
          <span>{modifiedLabel}</span>
        </div>
      )}
      <div
        ref={containerRef}
        role="group"
        aria-label={`Diff of ${originalLabel} versus ${modifiedLabel}`}
        className="max-h-[70vh] overflow-auto rounded-md border text-sm"
      />
    </div>
  );
}
