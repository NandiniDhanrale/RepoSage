import { useEffect, useState } from "react";
import { NavLink, Outlet } from "react-router-dom";

const NAV = [
  { to: "/", label: "Dashboard" },
  { to: "/repositories", label: "Repositories" },
  { to: "/search", label: "Code Search" },
  { to: "/issues", label: "Issues" },
  { to: "/agent-runs", label: "Agent Runs" },
  { to: "/pull-requests", label: "Pull Requests" },
  { to: "/analytics", label: "Analytics" },
  { to: "/settings", label: "Settings" },
];

export function Layout() {
  const [demoMode, setDemoMode] = useState(false);

  useEffect(() => {
    fetch("/api/v1/auth/me", { credentials: "include" })
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => setDemoMode(Boolean(data?.demo_mode)))
      .catch(() => setDemoMode(false));
  }, []);

  return (
    <div className="flex min-h-screen">
      <aside className="w-56 shrink-0 border-r border-slate-800 bg-surface px-4 py-6">
        <div className="mb-2 px-2 text-xl font-bold tracking-tight">
          Repo<span className="text-emerald-400">Sage</span>
        </div>
        {demoMode && (
          <div className="mb-6 rounded-md border border-amber-500/40 bg-amber-500/10 px-2 py-1.5 text-xs text-amber-300">
            Public portfolio demo — explore sample data and code search. Repository changes, approvals and new runs are disabled.
          </div>
        )}
        <nav className="space-y-1">
          {NAV.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === "/"}
              className={({ isActive }) =>
                `block rounded-md px-3 py-2 text-sm transition-colors ${
                  isActive
                    ? "bg-emerald-500/10 text-emerald-300"
                    : "text-slate-400 hover:bg-slate-800 hover:text-slate-200"
                }`
              }
            >
              {item.label}
            </NavLink>
          ))}
        </nav>
      </aside>
      <main className="flex-1 overflow-x-hidden px-8 py-6">
        <Outlet />
      </main>
    </div>
  );
}
