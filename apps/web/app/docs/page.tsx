import type { Metadata } from "next";

import { DocsTable } from "@/components/docs/docs-table";

export const metadata: Metadata = {
  title: "Doc health — docforge",
};

export default function DocsPage() {
  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Doc health</h1>
        <p className="text-sm text-muted-foreground">
          Health score, review status, and staleness for every ingested and generated doc.
        </p>
      </div>
      <DocsTable />
    </div>
  );
}
