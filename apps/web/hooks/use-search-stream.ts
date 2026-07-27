"use client";

import { useCallback, useRef, useState } from "react";

import { searchStreamUrl, type SearchStreamParams } from "@/lib/api";
import type { SearchResult } from "@/lib/types";

interface SearchStreamState {
  status: "idle" | "streaming" | "done" | "error";
  answer: string;
  citations: SearchResult[];
  error: string | null;
}

const INITIAL_STATE: SearchStreamState = { status: "idle", answer: "", citations: [], error: null };

export function useSearchStream() {
  const [state, setState] = useState<SearchStreamState>(INITIAL_STATE);
  const sourceRef = useRef<EventSource | null>(null);

  const stop = useCallback(() => {
    sourceRef.current?.close();
    sourceRef.current = null;
  }, []);

  const search = useCallback(
    (params: SearchStreamParams) => {
      stop();
      setState({ status: "streaming", answer: "", citations: [], error: null });

      const source = new EventSource(searchStreamUrl(params));
      sourceRef.current = source;

      source.addEventListener("citations", (event) => {
        const data = JSON.parse((event as MessageEvent).data) as { results: SearchResult[] };
        setState((prev) => ({ ...prev, citations: data.results }));
      });

      source.addEventListener("token", (event) => {
        const data = JSON.parse((event as MessageEvent).data) as { text: string };
        setState((prev) => ({ ...prev, answer: prev.answer + data.text }));
      });

      source.addEventListener("done", () => {
        setState((prev) => ({ ...prev, status: "done" }));
        stop();
      });

      // Fires both for a server-sent `event: error` (has JSON .data) and
      // for a native connection failure (plain Event, no .data) - the
      // `raw` guard below handles either case.
      source.addEventListener("error", (event) => {
        let message = "The search stream disconnected.";
        const raw = (event as MessageEvent).data;
        if (raw) {
          try {
            message = (JSON.parse(raw) as { message: string }).message;
          } catch {
            // keep the default message
          }
        }
        setState((prev) => ({ ...prev, status: "error", error: message }));
        stop();
      });
    },
    [stop],
  );

  const reset = useCallback(() => {
    stop();
    setState(INITIAL_STATE);
  }, [stop]);

  return { ...state, search, reset };
}
