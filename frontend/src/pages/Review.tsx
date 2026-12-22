import Editor from "@monaco-editor/react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate, useParams } from "react-router-dom";

import { StatusBadge } from "../components/StatusBadge";
import { api } from "../services/api";

/** Human review gate: full evidence, artifacts and risks before approve/reject. */
export function Review() {
  const { runId } = useParams<{ runId: string }>();
  const id = Number(runId);
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [comments, setComments] = useState("");

  const review = useQuery({
    queryKey: ["review", id],
    queryFn: () => api.getReview(id),
    enabled: Number.isFinite(id),
  });
  const decide = useMutation({
    mutationFn: (approved: boolean) =>
      approved ? api.approveRun(id, comments) : api.rejectRun(id, comments),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["agent-runs"] });
      navigate("/agent-runs");
    },
  });

  if (review.isLoading) return <p className="text-sm text-slate-500">Loading…</p>;
  if (review.error || !review.data) {
    return <p className="text-sm text-red-400">{String(review.error)}</p>;
  }
  const pkg = review.data;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">
            Review run {pkg.run.id}
          </h1>
          <a
            href={pkg.issue_url}
            target="_blank"
            rel="noreferrer"
            className="text-sm text-emerald-300 hover:underline"
          >
            {pkg.issue_title}
          </a>
        </div>
        <div className="flex gap-2">
          <StatusBadge status={pkg.category} />
          <StatusBadge status={pkg.priority} />
        </div>
      </div>

      {pkg.risks.length > 0 && (
        <section className="rounded-lg border border-amber-500/40 bg-amber-500/10 p-4">
          <h2 className="mb-2 text-sm font-semibold text-amber-300">Risks</h2>
          <ul className="list-inside list-disc text-sm text-amber-200">
            {pkg.risks.map((risk) => (
              <li key={risk}>{risk}</li>
            ))}
          </ul>
        </section>
      )}

      <section className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="rounded-lg border border-slate-800 p-4">
          <h3 className="mb-2 text-sm font-semibold">Validation</h3>
          <StatusBadge
            status={pkg.validation_passed ? "passed" : "not validated"}
          />
          <pre className="mt-2 max-h-40 overflow-auto text-xs text-slate-400">
            {pkg.validation_output || "sandbox output unavailable"}
          </pre>
        </div>
        <div className="rounded-lg border border-slate-800 p-4">
          <h3 className="mb-2 text-sm font-semibold">Relevant files</h3>
          <ul className="text-xs text-slate-400">
            {pkg.relevant_files.map((f) => (
              <li key={f}>{f}</li>
            ))}
            {pkg.relevant_files.length === 0 && <li>none localized</li>}
          </ul>
        </div>
        <div className="rounded-lg border border-slate-800 p-4">
          <h3 className="mb-2 text-sm font-semibold">Possible duplicates</h3>
          <ul className="text-xs text-slate-400">
            {pkg.duplicates.map((d) => (
              <li key={d.id}>
                issue {d.candidate_issue_id} · similarity{" "}
                {d.similarity_score.toFixed(3)}
              </li>
            ))}
            {pkg.duplicates.length === 0 && <li>none above threshold</li>}
          </ul>
        </div>
      </section>

      <section className="rounded-lg border border-slate-800 p-4">
        <h3 className="mb-2 text-sm font-semibold">Proposed patch</h3>
        <Editor
          height="320px"
          language="diff"
          value={pkg.proposed_patch || "# no patch generated"}
          theme="vs-dark"
          options={{ readOnly: true, minimap: { enabled: false } }}
        />
      </section>

      <section className="rounded-lg border border-slate-800 p-4">
        <h3 className="mb-2 text-sm font-semibold">Generated regression test</h3>
        <Editor
          height="240px"
          language="python"
          value={pkg.regression_test || "# no regression test generated"}
          theme="vs-dark"
          options={{ readOnly: true, minimap: { enabled: false } }}
        />
      </section>

      <section className="space-y-3">
        <textarea
          value={comments}
          onChange={(e) => setComments(e.target.value)}
          placeholder="Review comments (optional)"
          className="w-full rounded-md border border-slate-700 bg-surface px-3 py-2 text-sm outline-none focus:border-emerald-500"
          rows={3}
        />
        {decide.error && (
          <p className="text-sm text-red-400">{String(decide.error)}</p>
        )}
        <div className="flex gap-3">
          <button
            onClick={() => decide.mutate(true)}
            className="rounded-md bg-emerald-500 px-5 py-2 text-sm font-semibold text-slate-950 hover:bg-emerald-400"
          >
            Approve — create draft PR
          </button>
          <button
            onClick={() => decide.mutate(false)}
            className="rounded-md border border-red-900 px-5 py-2 text-sm text-red-400 hover:bg-red-950"
          >
            Reject
          </button>
        </div>
        <p className="text-xs text-slate-600">
          Approval is recorded with the exact artifact hash; the draft PR is
          created only if the patch is unchanged. RepoSage never merges.
        </p>
      </section>
    </div>
  );
}
