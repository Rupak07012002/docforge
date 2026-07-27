"use client";

import { type FormEvent, useState } from "react";
import { Loader2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useSearchStream } from "@/hooks/use-search-stream";

export function SearchExperience() {
  const [query, setQuery] = useState("");
  const { status, answer, citations, error, search } = useSearchStream();

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (!query.trim() || status === "streaming") return;
    search({ query: query.trim() });
  }

  const hasStarted = status !== "idle";

  return (
    <div className="space-y-6">
      <form onSubmit={handleSubmit} className="flex flex-col gap-2 sm:flex-row" role="search">
        <label htmlFor="search-query" className="sr-only">
          Ask a question about your docs
        </label>
        <Input
          id="search-query"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="How does the billing service calculate discounts?"
          className="flex-1"
        />
        <Button type="submit" disabled={status === "streaming" || !query.trim()}>
          {status === "streaming" ? (
            <>
              <Loader2 className="mr-2 h-4 w-4 animate-spin" aria-hidden="true" />
              Searching…
            </>
          ) : (
            "Search"
          )}
        </Button>
      </form>

      {status === "error" && (
        <p
          role="alert"
          className="rounded-md border border-destructive/30 bg-destructive/5 p-4 text-sm text-destructive"
        >
          {error ?? "Something went wrong."}
        </p>
      )}

      {hasStarted && status !== "error" && (
        <div className="grid gap-6 lg:grid-cols-[2fr_1fr]">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Answer</CardTitle>
            </CardHeader>
            <CardContent>
              <div
                aria-live="polite"
                aria-atomic="false"
                className="whitespace-pre-wrap text-sm leading-relaxed"
              >
                {answer || (status === "streaming" ? "Thinking…" : "")}
                {status === "streaming" && (
                  <span
                    className="ml-0.5 inline-block h-4 w-2 animate-pulse bg-foreground/50 align-text-bottom"
                    aria-hidden="true"
                  />
                )}
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Sources</CardTitle>
            </CardHeader>
            <CardContent>
              {citations.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  {status === "streaming" ? "Looking…" : "No sources found."}
                </p>
              ) : (
                <ol className="space-y-3">
                  {citations.map((result) => (
                    <li key={result.chunk_id} className="text-sm">
                      <p className="font-mono text-xs text-muted-foreground">{result.citation.locator}</p>
                      {result.symbol_name && <p className="font-medium">{result.symbol_name}</p>}
                      <p className="line-clamp-3 text-muted-foreground">{result.content}</p>
                    </li>
                  ))}
                </ol>
              )}
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
