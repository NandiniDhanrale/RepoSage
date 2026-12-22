import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { StatusBadge } from "../components/StatusBadge";
import { api } from "../services/api";
import { shortSha } from "../utils/format";

/** Connect, index and disconnect repositories. */
export function Repositories() {
  const queryClient = useQueryClient();
  const [fullName, setFullName] = useState("");
  const repos = useQuery({
    queryKey: ["repositories"],
    queryFn: api.listRepositories,
  });

  const connect = useMutation({
    mutationFn: api.connectRepository,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["repositories"] }),
  });
  const index = useMutation({
    mutationFn: api.triggerIndexing,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["repositories"] }),
  });
  const disconnect = useMutation({
    mutationFn: api.disconnectRepository,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["repositories"] }),
  });

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Repositories</h1>

      <form
        className="flex gap-3"
        onSubmit={(e) => {
          e.preventDefault();
          if (fullName.includes("/")) connect.mutate(fullName.trim());
        }}
      >
        <input
          value={fullName}
          onChange={(e) => setFullName(e.target.value)}
          placeholder="owner/repository"
          className="w-72 rounded-md border border-slate-700 bg-surface px-3 py-2 text-sm outline-none focus:border-emerald-500"
        />
        <button
          type="submit"
          className="rounded-md bg-emerald-500 px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-emerald-400"
        >
          Connect
        </button>
      </form>
      {connect.error && (
        <p className="text-sm text-red-400">{String(connect.error)}</p>
      )}

      <ul className="divide-y divide-slate-800 rounded-lg border border-slate-800">
        {repos.data?.items.map((repo) => (
          <li key={repo.id} className="px-4 py-3">
            <div className="flex items-center justify-between">
              <div>
                <div className="font-medium text-slate-200">{repo.full_name}</div>
                <div className="text-xs text-slate-500">
                  branch {repo.default_branch} · indexed{" "}
                  {shortSha(repo.last_indexed_sha)}
                </div>
              </div>
              <div className="flex items-center gap-3">
                <StatusBadge status={repo.indexing_status} />
                <button
                  onClick={() => index.mutate(repo.id)}
                  className="rounded-md border border-slate-700 px-3 py-1.5 text-xs text-slate-300 hover:bg-slate-800"
                >
                  Index
                </button>
                <button
                  onClick={() => {
                    if (confirm(`Disconnect ${repo.full_name}? Indexed data is deleted.`))
                      disconnect.mutate(repo.id);
                  }}
                  className="rounded-md border border-red-900 px-3 py-1.5 text-xs text-red-400 hover:bg-red-950"
                >
                  Disconnect
                </button>
              </div>
            </div>
          </li>
        ))}
        {repos.data?.items.length === 0 && (
          <li className="px-4 py-6 text-center text-sm text-slate-500">
            No repositories connected yet.
          </li>
        )}
      </ul>
    </div>
  );
}
