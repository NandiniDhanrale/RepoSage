/** Small formatting helpers shared across pages. */

export function formatDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString();
}

export function shortSha(sha: string | null | undefined): string {
  return sha ? sha.slice(0, 8) : "—";
}

export function formatUsd(amount: number): string {
  return `$${amount.toFixed(4)}`;
}

export function percent(value: number): string {
  return `${Math.round(value * 100)}%`;
}
