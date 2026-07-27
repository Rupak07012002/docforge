import type {
  DocHealth,
  PaginatedResponse,
  ReviewDecision,
  ReviewTaskDetail,
  ReviewTaskSummary,
} from "@/lib/types";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
  });
  if (!res.ok) {
    const body = await res.text().catch(() => "");
    throw new ApiError(body || `${res.status} ${res.statusText}`, res.status);
  }
  return res.json() as Promise<T>;
}

function toQuery(params: object): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params) as [string, string | number | undefined | null][]) {
    if (value !== undefined && value !== null && value !== "") {
      search.set(key, String(value));
    }
  }
  const qs = search.toString();
  return qs ? `?${qs}` : "";
}

export interface ListDocsParams {
  sort?: string;
  order?: "asc" | "desc";
  status?: string;
  search?: string;
  page?: number;
  page_size?: number;
}

export function listDocs(params: ListDocsParams = {}): Promise<PaginatedResponse<DocHealth>> {
  return request(`/api/docs${toQuery(params)}`);
}

export interface ListReviewTasksParams {
  decision?: ReviewDecision;
  task_type?: string;
  page?: number;
  page_size?: number;
}

export function listReviewTasks(
  params: ListReviewTasksParams = {},
): Promise<PaginatedResponse<ReviewTaskSummary>> {
  return request(`/api/review-tasks${toQuery(params)}`);
}

export function getReviewTask(id: string): Promise<ReviewTaskDetail> {
  return request(`/api/review-tasks/${id}`);
}

export function decideReviewTask(
  id: string,
  decision: ReviewDecision,
  note?: string,
): Promise<ReviewTaskSummary> {
  return request(`/api/review-tasks/${id}/decision`, {
    method: "POST",
    body: JSON.stringify({ decision, note }),
  });
}

export interface SearchStreamParams {
  query: string;
  limit?: number;
  sourceArtifactId?: string;
  docType?: string;
  language?: string;
  chunkType?: string;
  pathPrefix?: string;
}

export function searchStreamUrl(params: SearchStreamParams): string {
  return `${API_URL}/api/search/stream${toQuery({
    query: params.query,
    limit: params.limit,
    source_artifact_id: params.sourceArtifactId,
    doc_type: params.docType,
    language: params.language,
    chunk_type: params.chunkType,
    path_prefix: params.pathPrefix,
  })}`;
}
