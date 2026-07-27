"use client";

import { type FormEvent, useState } from "react";

import { SortableHeader } from "@/components/docs/sortable-header";
import { RelativeTime } from "@/components/relative-time";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useDocs } from "@/hooks/use-docs";
import { DOC_STATUS_BADGE_VARIANT, DOC_STATUS_LABEL, formatHealthScore } from "@/lib/format";
import type { DocStatus } from "@/lib/types";

const PAGE_SIZE = 20;

const STATUS_OPTIONS: { value: DocStatus | "all"; label: string }[] = [
  { value: "all", label: "All statuses" },
  { value: "healthy", label: "Healthy" },
  { value: "needs_review", label: "Needs review" },
  { value: "drifted", label: "Drifted" },
  { value: "unreviewed", label: "Unreviewed" },
];

export function DocsTable() {
  const [sort, setSort] = useState("updated_at");
  const [order, setOrder] = useState<"asc" | "desc">("desc");
  const [status, setStatus] = useState<string>("all");
  const [search, setSearch] = useState("");
  const [searchInput, setSearchInput] = useState("");
  const [page, setPage] = useState(1);

  const { data, isLoading, isError, isFetching } = useDocs({
    sort,
    order,
    status: status === "all" ? undefined : status,
    search: search || undefined,
    page,
    page_size: PAGE_SIZE,
  });

  function handleSort(field: string) {
    if (sort === field) {
      setOrder((prev) => (prev === "asc" ? "desc" : "asc"));
    } else {
      setSort(field);
      setOrder("asc");
    }
    setPage(1);
  }

  function handleSearchSubmit(event: FormEvent) {
    event.preventDefault();
    setSearch(searchInput.trim());
    setPage(1);
  }

  const totalPages = data ? Math.max(1, Math.ceil(data.total / PAGE_SIZE)) : 1;

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <form onSubmit={handleSearchSubmit} className="flex w-full max-w-sm items-center gap-2" role="search">
          <label htmlFor="doc-search" className="sr-only">
            Search docs by path
          </label>
          <Input
            id="doc-search"
            placeholder="Search by path…"
            value={searchInput}
            onChange={(event) => setSearchInput(event.target.value)}
          />
          <Button type="submit" variant="secondary">
            Search
          </Button>
        </form>

        <div className="flex items-center gap-2">
          <label htmlFor="status-filter" className="text-sm text-muted-foreground">
            Status
          </label>
          <Select
            value={status}
            onValueChange={(value) => {
              setStatus(value);
              setPage(1);
            }}
          >
            <SelectTrigger id="status-filter" className="w-[170px]">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {STATUS_OPTIONS.map((option) => (
                <SelectItem key={option.value} value={option.value}>
                  {option.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      </div>

      <div className="rounded-md border">
        <Table>
          <caption className="sr-only">Documentation health status</caption>
          <TableHeader>
            <TableRow>
              <SortableHeader field="path" label="Doc" sort={sort} order={order} onSort={handleSort} />
              <TableHead>Status</TableHead>
              <SortableHeader field="health_score" label="Health" sort={sort} order={order} onSort={handleSort} />
              <SortableHeader
                field="last_verified_at"
                label="Last verified"
                sort={sort}
                order={order}
                onSort={handleSort}
              />
              <SortableHeader field="updated_at" label="Updated" sort={sort} order={order} onSort={handleSort} />
            </TableRow>
          </TableHeader>
          <TableBody>
            {isLoading &&
              Array.from({ length: 5 }).map((_, i) => (
                <TableRow key={i}>
                  <TableCell colSpan={5}>
                    <Skeleton className="h-5 w-full" />
                  </TableCell>
                </TableRow>
              ))}

            {isError && (
              <TableRow>
                <TableCell colSpan={5} className="py-8 text-center text-sm text-destructive">
                  Couldn&apos;t load docs. Is the API running?
                </TableCell>
              </TableRow>
            )}

            {!isLoading && !isError && data?.items.length === 0 && (
              <TableRow>
                <TableCell colSpan={5} className="py-8 text-center text-sm text-muted-foreground">
                  No docs match these filters.
                </TableCell>
              </TableRow>
            )}

            {!isLoading &&
              data?.items.map((doc) => (
                <TableRow key={doc.id}>
                  <TableCell>
                    <div className="font-medium">{doc.path}</div>
                    {doc.title && <div className="text-xs text-muted-foreground">{doc.title}</div>}
                  </TableCell>
                  <TableCell>
                    <Badge variant={DOC_STATUS_BADGE_VARIANT[doc.status]}>
                      {DOC_STATUS_LABEL[doc.status]}
                    </Badge>
                  </TableCell>
                  <TableCell>{formatHealthScore(doc.health_score)}</TableCell>
                  <TableCell>
                    <RelativeTime value={doc.last_verified_at} />
                  </TableCell>
                  <TableCell>
                    <RelativeTime value={doc.updated_at} />
                  </TableCell>
                </TableRow>
              ))}
          </TableBody>
        </Table>
      </div>

      <div className="flex items-center justify-between text-sm text-muted-foreground" aria-live="polite">
        <span>
          {data ? `${data.total} doc${data.total === 1 ? "" : "s"}` : ""}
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
