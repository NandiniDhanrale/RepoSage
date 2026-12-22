import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Route, Routes } from "react-router-dom";

import { Layout } from "./components/Layout";
import { AgentRuns } from "./pages/AgentRuns";
import { Analytics } from "./pages/Analytics";
import { CodeSearch } from "./pages/CodeSearch";
import { Issues } from "./pages/Issues";
import { Landing } from "./pages/Landing";
import { Overview } from "./pages/Overview";
import { PullRequests } from "./pages/PullRequests";
import { Repositories } from "./pages/Repositories";
import { Review } from "./pages/Review";
import { Settings } from "./pages/Settings";

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: 1, staleTime: 10_000 } },
});

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route path="/welcome" element={<Landing />} />
          <Route element={<Layout />}>
            <Route path="/" element={<Overview />} />
            <Route path="/repositories" element={<Repositories />} />
            <Route path="/search" element={<CodeSearch />} />
            <Route path="/issues" element={<Issues />} />
            <Route path="/agent-runs" element={<AgentRuns />} />
            <Route path="/agent-runs/:runId/review" element={<Review />} />
            <Route path="/pull-requests" element={<PullRequests />} />
            <Route path="/analytics" element={<Analytics />} />
            <Route path="/settings" element={<Settings />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  );
}
