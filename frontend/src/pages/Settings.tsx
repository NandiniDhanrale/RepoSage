/** Settings: configuration is server-side (.env); this page documents it. */
export function Settings() {
  const rows: Array<[string, string]> = [
    ["DEMO_MODE", "Run without paid credentials (hash embeddings + heuristic agents)"],
    ["DATABASE_URL", "PostgreSQL + pgvector connection string"],
    ["REDIS_URL", "Celery broker / result backend"],
    ["GITHUB_CLIENT_ID / GITHUB_CLIENT_SECRET", "OAuth app credentials"],
    ["GITHUB_WEBHOOK_SECRET", "HMAC-SHA256 webhook verification"],
    ["GITHUB_TOKEN", "Repo read + draft PR write access"],
    ["OPENROUTER_API_KEY", "Optional LLM provider; heuristic fallback without it"],
    ["SANDBOX_ENABLED", "Docker-isolated test execution (default off)"],
    ["AGENT_TOKEN_BUDGET / AGENT_MAX_RETRIES", "Bounded autonomous retries"],
    ["DUPLICATE_THRESHOLD", "Cosine-similarity threshold for duplicates (0.85)"],
  ];

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Settings</h1>
      <p className="text-sm text-slate-500">
        Configuration lives in <code>.env</code> (see <code>.env.example</code>)
        and is read by the backend at startup. Secrets are never exposed to the
        frontend.
      </p>
      <table className="w-full border-collapse text-sm">
        <thead>
          <tr className="border-b border-slate-800 text-left text-slate-400">
            <th className="py-2 pr-4 font-medium">Variable</th>
            <th className="py-2 font-medium">Purpose</th>
          </tr>
        </thead>
        <tbody>
          {rows.map(([key, desc]) => (
            <tr key={key} className="border-b border-slate-800/60">
              <td className="py-2 pr-4 font-mono text-xs text-emerald-300">{key}</td>
              <td className="py-2 text-slate-400">{desc}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
