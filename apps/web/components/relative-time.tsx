"use client";

import { formatDistanceToNow } from "date-fns";

export function RelativeTime({ value, fallback = "Never" }: { value: string | null; fallback?: string }) {
  if (!value) return <span className="text-muted-foreground">{fallback}</span>;

  const date = new Date(value);
  return (
    <time dateTime={value} title={date.toLocaleString()}>
      {formatDistanceToNow(date, { addSuffix: true })}
    </time>
  );
}
