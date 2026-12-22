/** Typed client for the RepoSage /api/v1 backend. */

import type {
  AgentRunDetail,
  AgentRunSummary,
  AskResponse,
  DuplicateCandidate,
  IndexingStatus,
  Issue,
  Metrics,
  Page,
  PullRequest,
  Repository,
  RepositoryOverview,
  ReviewPackage,
  SearchResponse,
} from "../types/api";

const BASE = "/api/v1";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(`${BASE}${path}`, {
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!resp.ok) {
    let detail = resp.statusText;
    try {
      detail = (await resp.json()).detail ?? detail;
    } catch {
      /* non-JSON error body */
    }
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return resp.json() as Promise<T>;
}

export const api = {
  // repositories
  listRepositories: () => request<Page<Repository>>("/repositories"),
  connectRepository: (full_name: string) =>
    request<Repository>("/repositories", {
      method: "POST",
      body: JSON.stringify({ full_name }),
    }),
  disconnectRepository: (id: number) =>
    request<void>(`/repositories/${id}`, { method: "DELETE" }),
  triggerIndexing: (id: number) =>
    request<{ status: string }>(`/repositories/${id}/index`, { method: "POST" }),
  indexingStatus: (id: number) =>
    request<IndexingStatus>(`/repositories/${id}/index/status`),
  repositoryOverview: (id: number) =>
    request<RepositoryOverview>(`/repositories/${id}/overview`),

  // search
  search: (repoId: number, query: string, method = "hybrid") =>
    request<SearchResponse>(`/repositories/${repoId}/search`, {
      method: "POST",
      body: JSON.stringify({ query, method }),
    }),
  ask: (repoId: number, question: string) =>
    request<AskResponse>(`/repositories/${repoId}/ask`, {
      method: "POST",
      body: JSON.stringify({ question }),
    }),

  // issues
  listIssues: (repoId: number, category?: string) =>
    request<Page<Issue>>(
      `/repositories/${repoId}/issues${category ? `?category=${category}` : ""}`
    ),
  getIssue: (id: number) => request<Issue>(`/issues/${id}`),
  classifyIssue: (id: number) =>
    request<Record<string, unknown>>(`/issues/${id}/classify`, { method: "POST" }),
  issueDuplicates: (id: number) =>
    request<DuplicateCandidate[]>(`/issues/${id}/duplicates`),
  analyzeIssue: (id: number) =>
    request<{ status: string }>(`/issues/${id}/analyze`, { method: "POST" }),

  // agent runs
  listAgentRuns: () => request<AgentRunSummary[]>("/agent-runs"),
  getAgentRun: (id: number) => request<AgentRunDetail>(`/agent-runs/${id}`),
  cancelRun: (id: number) =>
    request<AgentRunDetail>(`/agent-runs/${id}/cancel`, { method: "POST" }),
  retryRun: (id: number) =>
    request<{ status: string }>(`/agent-runs/${id}/retry`, { method: "POST" }),

  // approvals (human-in-the-loop)
  getReview: (runId: number) =>
    request<ReviewPackage>(`/agent-runs/${runId}/review`),
  approveRun: (runId: number, comments: string) =>
    request<AgentRunDetail>(`/agent-runs/${runId}/approve`, {
      method: "POST",
      body: JSON.stringify({ comments }),
    }),
  rejectRun: (runId: number, comments: string) =>
    request<AgentRunDetail>(`/agent-runs/${runId}/reject`, {
      method: "POST",
      body: JSON.stringify({ comments }),
    }),

  // pull requests + metrics
  listPullRequests: () => request<PullRequest[]>("/pull-requests"),
  metrics: () => request<Metrics>("/metrics"),
};

export function runEventsUrl(runId: number): string {
  return `${BASE}/agent-runs/${runId}/events`;
}
