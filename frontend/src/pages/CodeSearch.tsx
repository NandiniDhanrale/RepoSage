import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { api } from "../services/api";
import type { SearchResponse } from "../types/api";

/** Semantic code search with method selector and real source citations. */
export function CodeSearch() {
  const repos = useQuery({
    queryKey: ["repositories"],
    queryFn: api.listRepositories,
  });
  const [repoId, setRepoId] = useState<number | null>(null);
  const [method, setMethod] = useState("hybrid");
  const [query, setQuery] = useState("");
  const [result, setResult] = useState<SearchResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const effectiveRepo = repoId ?? repos.data?.items[0]?.id ?? null;

  async function runSearch() {
    if (effectiveRepo === null || !query.trim()) return;
    setLoading(true);
    setError(null);
    try {
      setResult(await api.search(effectiveRepo, query, method));
    } catch (exc) {
      setError(String(exc));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Code Search</h1>

      <div className="flex flex-wrap gap-3">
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
          value={method}
          onChange={(e) => setMethod(e.target.value)}
          className="rounded-md border border-slate-700 bg-surface px-3 py-2 text-sm"
        >
          <option value="hybrid">hybrid (semantic + keyword, RRF)</option>
          <option value="semantic">semantic</option>
          <option value="keyword">keyword</option>
        </select>
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && runSearch()}
          placeholder="password validation logic"
          className="w-96 rounded-md border border-slate-700 bg-surface px-3 py-2 text-sm outline-none focus:border-emerald-500"
        />
        <button
          onClick={runSearch}
          disabled={loading}
          className="rounded-md bg-emerald-500 px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-emerald-400 disabled:opacity-50"
        >
          {loading ? "Searching…" : "Search"}
        </button>
      </div>
      {error && <p className="text-sm text-red-400">{error}</p>}

      <ul className="space-y-3">
        {result?.results.map((r) => (
          <li
            key={r.chunk_id}
            className="rounded-lg border border-slate-800 bg-surface p-4"
          >
            <div className="mb-2 flex items-center justify-between">
              <a
                href={r.source_url || undefined}
                target="_blank"
                rel="noreferrer"
                className="text-sm font-medium text-emerald-300 hover:underline"
              >
                {r.file_path}:{r.start_line}-{r.end_line}
              </a>
              <span className="text-xs text-slate-500">
                {r.symbol_type} {r.symbol_name} · score {r.score.toFixed(4)}
              </span>
            </div>
            <pre className="overflow-x-auto rounded bg-slate-950 p-3 text-xs text-slate-300">
              {r.content}
            </pre>
          </li>
        ))}
        {result && result.results.length === 0 && (
          <li className="text-sm text-slate-500">No matching code chunks.</li>
        )}
      </ul>
    </div>
  );
}
