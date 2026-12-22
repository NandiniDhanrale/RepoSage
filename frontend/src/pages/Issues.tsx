import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { StatusBadge } from "../components/StatusBadge";
import { api } from "../services/api";
import { formatDate } from "../utils/format";

const CATEGORIES = [
  "", "bug", "feature_request", "documentation", "performance", "security",
  "question", "refactoring", "testing", "other",
];

/** Issue management: filter, classify, trigger analysis. */
export function Issues() {
  const queryClient = useQueryClient();
  const repos = useQuery({
    queryKey: ["repositories"],
    queryFn: api.listRepositories,
  });
  const [repoId, setRepoId] = useState<number | null>(null);
  const [category, setCategory] = useState("");
  const effectiveRepo = repoId ?? repos.data?.items[0]?.id ?? null;

  const issues = useQuery({
    queryKey: ["issues", effectiveRepo, category],
    queryFn: () =>
      effectiveRepo === null
        ? Promise.resolve({ items: [], total: 0, limit: 50, offset: 0 })
        : api.listIssues(effectiveRepo, category || undefined),
    enabled: effectiveRepo !== null,
  });
  const analyze = useMutation({
    mutationFn: api.analyzeIssue,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["agent-runs"] }),
  });

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Issues</h1>

      <div className="flex gap-3">
        <select
          value={effectiveRepo ?? ""}
          onChange={(e) => setRepoId(Number(e.target.value))}
          className="rounded-md border border-slate-700 bg-surface px-3 py-2 text-sm"
        >
          {repos.data?.items.map((r) => (
            <option key={r.id} value={r.id}>
              {r.full_name}
            </option>
          ))}
        </select>
        <select
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          className="rounded-md border border-slate-700 bg-surface px-3 py-2 text-sm"
        >
          {CATEGORIES.map((c) => (
            <option key={c} value={c}>
              {c || "all categories"}
            </option>
          ))}
        </select>
      </div>

      <ul className="divide-y divide-slate-800 rounded-lg border border-slate-800">
        {issues.data?.items.map((issue) => (
          <li key={issue.id} className="px-4 py-3">
            <div className="flex items-center justify-between gap-4">
              <div className="min-w-0">
                <a
                  href={issue.url}
                  target="_blank"
                  rel="noreferrer"
                  className="block truncate text-sm font-medium text-slate-200 hover:text-emerald-300"
                >
                  #{issue.github_issue_number} {issue.title}
                </a>
                <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-slate-500">
                  <StatusBadge status={issue.category} />
                  <StatusBadge status={issue.priority} />
                  <span>{formatDate(issue.created_at)}</span>
                </div>
              </div>
              <button
                onClick={() => analyze.mutate(issue.id)}
                className="shrink-0 rounded-md bg-emerald-500 px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-emerald-400"
              >
                Analyze
              </button>
            </div>
          </li>
        ))}
        {issues.data?.items.length === 0 && (
          <li className="px-4 py-6 text-center text-sm text-slate-500">
            No issues synchronized. Issues arrive via GitHub webhooks once the
            repository is connected.
          </li>
        )}
      </ul>
    </div>
  );
}
