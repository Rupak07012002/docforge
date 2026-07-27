"use client";

import { ArrowDown, ArrowUp, ArrowUpDown } from "lucide-react";

import { TableHead } from "@/components/ui/table";

interface SortableHeaderProps {
  field: string;
  label: string;
  sort: string;
  order: "asc" | "desc";
  onSort: (field: string) => void;
}

export function SortableHeader({ field, label, sort, order, onSort }: SortableHeaderProps) {
  const isActive = sort === field;
  const ariaSort = isActive ? (order === "asc" ? "ascending" : "descending") : "none";

  return (
    <TableHead aria-sort={ariaSort}>
      <button
        type="button"
        onClick={() => onSort(field)}
        className="inline-flex items-center gap-1 rounded-sm font-medium text-muted-foreground hover:text-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
      >
        {label}
        {isActive ? (
          order === "asc" ? (
            <ArrowUp className="h-3.5 w-3.5" aria-hidden="true" />
          ) : (
            <ArrowDown className="h-3.5 w-3.5" aria-hidden="true" />
          )
        ) : (
          <ArrowUpDown className="h-3.5 w-3.5 opacity-40" aria-hidden="true" />
        )}
      </button>
    </TableHead>
  );
}
