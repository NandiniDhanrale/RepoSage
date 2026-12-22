import { useQuery } from "@tanstack/react-query";

import { StatusBadge } from "../components/StatusBadge";
import { api } from "../services/api";
import { formatDate } from "../utils/format";

/** Draft pull requests created through the human approval gate. */
export function PullRequests() {
  const prs = useQuery({
    queryKey: ["pull-requests"],
    queryFn: api.listPullRequests,
  });

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Pull Requests</h1>
      <p className="text-sm text-slate-500">
        Draft PRs only — created after explicit human approval, never merged
        automatically.
      </p>
      <ul className="divide-y divide-slate-800 rounded-lg border border-slate-800">
        {prs.data?.map((pr) => (
          <li key={pr.id} className="flex items-center justify-between px-4 py-3">
            <div>
              <a
                href={pr.github_pr_url}
                target="_blank"
                rel="noreferrer"
                className="text-sm font-medium text-emerald-300 hover:underline"
              >
                {pr.branch_name}
              </a>
              <div className="text-xs text-slate-500">
                run {pr.agent_run_id} · {formatDate(pr.created_at)}
              </div>
            </div>
            <StatusBadge status={pr.status} />
          </li>
        ))}
        {prs.data?.length === 0 && (
          <li className="px-4 py-6 text-center text-sm text-slate-500">
            No draft pull requests yet.
          </li>
        )}
      </ul>
    </div>
  );
}
