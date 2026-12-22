const STYLES: Record<string, string> = {
  completed: "bg-emerald-500/15 text-emerald-300",
  running: "bg-sky-500/15 text-sky-300",
  queued: "bg-slate-500/15 text-slate-300",
  review_required: "bg-amber-500/15 text-amber-300",
  failed: "bg-rose-500/15 text-rose-300",
  rejected: "bg-rose-500/15 text-rose-300",
};

const LABELS: Record<string, string> = {
  completed: "Completed",
  running: "Running",
  queued: "Queued",
  review_required: "Review required",
  failed: "Failed",
  rejected: "Rejected",
};

export function StatusBadge({ status }: { status: string }) {
  const style = STYLES[status] ?? "bg-slate-500/15 text-slate-300";
  return (
    <span className={`inline-block rounded-full px-2.5 py-1 text-xs font-medium ${style}`}>
      {LABELS[status] ?? status}
    </span>
  );
}
