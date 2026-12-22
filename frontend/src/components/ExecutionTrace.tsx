import type { AgentStep } from "../types/api";
import { formatDate } from "../utils/format";

/** Vertical timeline of one agent run's persisted execution steps. */
export function ExecutionTrace({ steps }: { steps: AgentStep[] }) {
  if (steps.length === 0) {
    return <p className="text-sm text-slate-500">No execution steps yet.</p>;
  }
  return (
    <ol className="relative space-y-4 border-l border-slate-700 pl-5">
      {steps.map((step) => (
        <li key={step.id} className="relative">
          <span className="absolute -left-[1.44rem] top-1.5 h-2.5 w-2.5 rounded-full bg-emerald-400" />
          <div className="text-sm font-medium text-slate-200">
            {step.sanitized_output || step.node_name}
          </div>
          <div className="text-xs text-slate-500">
            {step.node_name} · {step.execution_duration_seconds.toFixed(1)}s ·{" "}
            {formatDate(step.created_at)}
          </div>
        </li>
      ))}
    </ol>
  );
}
