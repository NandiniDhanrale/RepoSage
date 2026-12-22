import { useQuery } from "@tanstack/react-query";
import {
  Bar,
  BarChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { StatCard } from "../components/StatCard";
import { api } from "../services/api";
import { formatUsd } from "../utils/format";

/** Operational analytics computed from real rows in /metrics.
 * No fabricated or projected numbers are displayed as real results. */
export function Analytics() {
  const metrics = useQuery({ queryKey: ["metrics"], queryFn: api.metrics });

  const statusData = Object.entries(metrics.data?.agent_runs_by_status ?? {}).map(
    ([status, count]) => ({ status, count })
  );

  return (
    <div className="space-y-8">
      <h1 className="text-2xl font-bold">Analytics</h1>
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard label="Agent runs" value={metrics.data?.agent_runs ?? "—"} />
        <StatCard
          label="Tokens used"
          value={metrics.data?.total_tokens_used ?? "—"}
        />
        <StatCard
          label="Estimated cost"
          value={
            metrics.data ? formatUsd(metrics.data.total_estimated_cost_usd) : "—"
          }
        />
        <StatCard label="Draft PRs" value={metrics.data?.pull_requests ?? "—"} />
      </div>

      <section className="rounded-lg border border-slate-800 p-4">
        <h2 className="mb-4 text-lg font-semibold">Runs by status</h2>
        {statusData.length === 0 ? (
          <p className="text-sm text-slate-500">
            No runs recorded yet — this chart only reflects real executions.
          </p>
        ) : (
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={statusData}>
              <XAxis dataKey="status" stroke="#64748b" fontSize={12} />
              <YAxis stroke="#64748b" fontSize={12} allowDecimals={false} />
              <Tooltip
                contentStyle={{ background: "#0f172a", border: "#334155" }}
              />
              <Bar dataKey="count" fill="#34d399" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        )}
      </section>
      <p className="text-xs text-slate-600">
        Retrieval-quality benchmark numbers live in evaluations/reports and are
        only published when actually measured.
      </p>
    </div>
  );
}
