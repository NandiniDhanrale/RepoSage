import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";

import { ExecutionTrace } from "../components/ExecutionTrace";
import { StatusBadge } from "../components/StatusBadge";
import { useAgentRunEvents } from "../hooks/useAgentRunEvents";
import { api } from "../services/api";
import { formatDate, formatUsd } from "../utils/format";

/** Agent execution monitoring with a live SSE trace per selected run. */
export function AgentRuns() {
  const queryClient = useQueryClient();
  const runs = useQuery({ queryKey: ["agent-runs"], queryFn: api.listAgentRuns });
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const detail = useQuery({
    queryKey: ["agent-run", selectedId],
    queryFn: () =>
      selectedId === null
        ? Promise.reject(new Error("no run selected"))
        : api.getAgentRun(selectedId),
    enabled: selectedId !== null,
    refetchInterval: 4000,
  });
  const live = useAgentRunEvents(selectedId);
  const cancel = useMutation({
    mutationFn: api.cancelRun,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["agent-runs"] }),
  });

  const steps = detail.data?.steps ?? live.steps;

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Agent Runs</h1>
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <ul className="divide-y divide-slate-800 rounded-lg border border-slate-800">
          {runs.data?.map((run) => (
            <li key={run.id}>
              <button
                onClick={() => setSelectedId(run.id)}
                className={`flex w-full items-center justify-between px-4 py-3 text-left hover:bg-slate-800/50 ${
                  selectedId === run.id ? "bg-slate-800/70" : ""
                }`}
              >
                <div>
                  <div className="text-sm font-medium text-slate-200">
                    #{run.issue_number} {run.issue_title}
                  </div>
                  <div className="text-xs text-slate-500">
                    {run.current_step || "—"} · {formatDate(run.created_at)}
                  </div>
                </div>
                <StatusBadge status={run.status} />
              </button>
            </li>
          ))}
          {runs.data?.length === 0 && (
            <li className="px-4 py-6 text-center text-sm text-slate-500">
              No agent runs yet.
            </li>
          )}
        </ul>

        <section className="rounded-lg border border-slate-800 p-4">
          {selectedId === null && (
            <p className="text-sm text-slate-500">Select a run to inspect it.</p>
          )}
          {detail.data && (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <div className="font-semibold">Run {detail.data.id}</div>
                  <div className="text-xs text-slate-500">
                    workflow {detail.data.workflow_version} · tokens{" "}
                    {detail.data.token_usage} · est.{" "}
                    {formatUsd(detail.data.estimated_cost_usd)}
                  </div>
                </div>
                <div className="flex gap-2">
                  {["queued", "running"].includes(detail.data.status) && (
                    <button
                      onClick={() => cancel.mutate(detail.data!.id)}
                      className="rounded-md border border-red-900 px-3 py-1.5 text-xs text-red-400 hover:bg-red-950"
                    >
                      Cancel
                    </button>
                  )}
                  {detail.data.status === "review_required" && (
                    <Link
                      to={`/agent-runs/${detail.data.id}/review`}
                      className="rounded-md bg-emerald-500 px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-emerald-400"
                    >
                      Review
                    </Link>
                  )}
                </div>
              </div>
              {detail.data.error && (
                <p className="rounded bg-red-950/50 p-2 text-xs text-red-300">
                  {detail.data.error}
                </p>
              )}
              <ExecutionTrace steps={steps} />
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
