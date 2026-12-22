import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";

import { StatCard } from "../components/StatCard";
import { StatusBadge } from "../components/StatusBadge";
import { api } from "../services/api";
import { formatDate } from "../utils/format";

/** Dashboard: real operational counters from /metrics plus recent runs. */
export function Overview() {
  const metrics = useQuery({ queryKey: ["metrics"], queryFn: api.metrics });
  const runs = useQuery({ queryKey: ["agent-runs"], queryFn: api.listAgentRuns });
  const pending =
    runs.data?.filter((r) => r.status === "review_required").length ?? 0;

  return (
    <div className="space-y-8">
      <h1 className="text-2xl font-bold">Dashboard</h1>
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard label="Repositories" value={metrics.data?.repositories ?? "—"} />
        <StatCard label="Issues analyzed" value={metrics.data?.issues ?? "—"} />
        <StatCard label="Pending review" value={pending} accent={pending > 0} />
        <StatCard label="Draft PRs" value={metrics.data?.pull_requests ?? "—"} />
      </div>

      <section>
        <h2 className="mb-3 text-lg font-semibold">Recent agent runs</h2>
        {runs.isLoading && <p className="text-sm text-slate-500">Loading…</p>}
        {runs.error && (
          <p className="text-sm text-red-400">
            Backend unreachable — start the API (make dev) to see live data.
          </p>
        )}
        <ul className="divide-y divide-slate-800 rounded-lg border border-slate-800">
          {runs.data?.slice(0, 8).map((run) => (
            <li key={run.id}>
              <Link
                to={
                  run.status === "review_required"
                    ? `/agent-runs/${run.id}/review`
                    : "/agent-runs"
                }
                className="flex items-center justify-between px-4 py-3 hover:bg-slate-800/50"
              >
                <div>
                  <div className="text-sm font-medium text-slate-200">
                    #{run.issue_number} {run.issue_title}
                  </div>
                  <div className="text-xs text-slate-500">
                    run {run.id} · {formatDate(run.created_at)}
                  </div>
                </div>
                <StatusBadge status={run.status} />
              </Link>
            </li>
          ))}
          {runs.data?.length === 0 && (
            <li className="px-4 py-6 text-center text-sm text-slate-500">
              No agent runs yet. Connect a repository and analyze an issue.
            </li>
          )}
        </ul>
      </section>
    </div>
  );
}
