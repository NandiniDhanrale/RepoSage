import { Link } from "react-router-dom";

/** Public landing page explaining what RepoSage does. */
export function Landing() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-background px-6 text-center">
      <h1 className="text-4xl font-bold tracking-tight">
        Repo<span className="text-emerald-400">Sage</span>
      </h1>
      <p className="mt-4 max-w-xl text-slate-400">
        Agentic AI for GitHub repository maintenance: issue triage, duplicate
        detection, semantic code search, regression test generation and
        sandbox-validated draft pull requests — always gated on human approval.
      </p>
      <div className="mt-8 flex gap-4">
        <a
          href="/api/v1/auth/github"
          className="rounded-md bg-emerald-500 px-5 py-2.5 text-sm font-semibold text-slate-950 hover:bg-emerald-400"
        >
          Sign in with GitHub
        </a>
        <Link
          to="/"
          className="rounded-md border border-slate-700 px-5 py-2.5 text-sm text-slate-300 hover:bg-slate-800"
        >
          Open dashboard
        </Link>
      </div>
      <p className="mt-10 text-xs text-slate-600">
        Open source · human-in-the-loop by design · never auto-merges
      </p>
    </div>
  );
}
