interface Props {
  label: string;
  value: string | number;
  hint?: string;
  accent?: boolean;
}

export function StatCard({ label, value, hint, accent }: Props) {
  return (
    <div
      className={`rounded-xl border p-5 ${
        accent
          ? "border-amber-500/40 bg-amber-500/5"
          : "border-slate-800 bg-surface-soft"
      }`}
    >
      <div className="text-sm text-slate-400">{label}</div>
      <div className="mt-2 text-3xl font-semibold tracking-tight">{value}</div>
      {hint && <div className="mt-1 text-xs text-slate-500">{hint}</div>}
    </div>
  );
}
