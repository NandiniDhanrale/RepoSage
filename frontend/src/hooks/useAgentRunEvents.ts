import { useEffect, useState } from "react";

import { runEventsUrl } from "../services/api";
import type { AgentStep } from "../types/api";

/** Subscribe to a run's Server-Sent Events step stream. */
export function useAgentRunEvents(runId: number | null) {
  const [steps, setSteps] = useState<AgentStep[]>([]);
  const [done, setDone] = useState<string | null>(null);

  useEffect(() => {
    if (runId === null) return;
    setSteps([]);
    setDone(null);
    const source = new EventSource(runEventsUrl(runId));
    source.addEventListener("step", (event) => {
      const step = JSON.parse((event as MessageEvent).data) as AgentStep;
      setSteps((prev) => [...prev.filter((s) => s.id !== step.id), step]);
    });
    source.addEventListener("done", (event) => {
      setDone(JSON.parse((event as MessageEvent).data).status as string);
      source.close();
    });
    source.onerror = () => source.close();
    return () => source.close();
  }, [runId]);

  return { steps, done };
}
