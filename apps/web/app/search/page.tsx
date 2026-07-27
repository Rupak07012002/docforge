import type { Metadata } from "next";

import { SearchExperience } from "@/components/search/search-experience";

export const metadata: Metadata = {
  title: "Search — docforge",
};

export default function SearchPage() {
  return (
    <div className="mx-auto max-w-4xl space-y-6 px-4 py-8 sm:px-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Search</h1>
        <p className="text-sm text-muted-foreground">
          Ask a question — the answer streams in as it&apos;s generated, grounded in cited source chunks.
        </p>
      </div>
      <SearchExperience />
    </div>
  );
}
