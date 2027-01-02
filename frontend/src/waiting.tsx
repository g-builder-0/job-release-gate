// How much is waiting on each screen, for the sidebar (D-102), with failed delivery updates (D-116). All data is synthetic.
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api, call } from "./api/client";
import type { JobCompliance, JobCoverage, Rule, RunningOver, Shortage, Substitution } from "./api/types";
import { useAsOf } from "./asOf";
import type { SCREENS } from "./routes";
import { dataProblems } from "./screens/DataProblems";
import { needsEngineer } from "./screens/Reviews";
import { countedSupply } from "./screens/supply";
import { useSession } from "./session";

const REFRESH_MS = 60_000;

export type Counts = Partial<Record<(typeof SCREENS)[number]["path"], number>>;

export function countWaiting(
  compliance: JobCompliance[],
  coverage: JobCoverage[],
  shortages: Shortage[],
  substitutions: Substitution[],
  rules: Rule[],
  failedUpdates = 0,
  runningOver: RunningOver[] = [],
): Counts {
  return {
    "/work-centers": runningOver.filter((step) => !step.added).length,
    "/shortages": shortages.length,
    "/updates": failedUpdates,
    "/reviews": substitutions.filter(needsEngineer).length,
    "/data": new Set(dataProblems(compliance, coverage).map((p) => p.job)).size, // jobs, not rows
    "/receiving": countedSupply(coverage).filter((c) => c.kind === "pending_receipt").length,
    "/rules": rules.filter((rule) => rule.status !== "reviewed").length,
  };
}

type Waiting = { counts: Counts; refresh: () => void };
const WaitingContext = createContext<Waiting>({ counts: {}, refresh: () => undefined });

export function WaitingProvider({ children }: { children: ReactNode }) {
  const { user } = useSession();
  const { asOf } = useAsOf();
  const [counts, setCounts] = useState<Counts>({});
  const [attempt, setAttempt] = useState(0);
  const refresh = useCallback(() => setAttempt((n) => n + 1), []);

  useEffect(() => setCounts({}), [user, asOf]);

  useEffect(() => {
    if (!user) return;
    let current = true;
    const params = { query: { as_of: asOf } };
    Promise.all([
      call(api.GET("/api/compliance/", { params })),
      call(api.GET("/api/coverage/", { params })),
      call(api.GET("/api/shortages/", { params })),
      call(api.GET("/api/substitutions/")),
      call(api.GET("/api/rules/")),
      call(api.GET("/api/delivery-updates/")),
      call(api.GET("/api/work-centers/", { params })),
    ])
      .then(
        ([{ jobs: compliance }, { jobs: coverage }, { shortages }, { substitutions }, { rules }, updates, { running_over }]) =>
          current &&
          setCounts(countWaiting(compliance, coverage, shortages, substitutions, rules, updates.status.failed, running_over)),
      )
      // The screens report errors; a stale count would mislead, so there is none. Catching here
      // also covers an answer that cannot be counted, which would otherwise go unhandled.
      .catch(() => current && setCounts({}));
    return () => {
      current = false;
    };
  }, [user, asOf, attempt]);

  useEffect(() => {
    if (!user) return;
    const timer = window.setInterval(refresh, REFRESH_MS);
    return () => window.clearInterval(timer);
  }, [user, refresh]);

  return <WaitingContext.Provider value={{ counts, refresh }}>{children}</WaitingContext.Provider>;
}

export function useWaiting(): Waiting {
  return useContext(WaitingContext);
}
