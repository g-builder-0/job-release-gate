// Load data for a screen, with loading, error and retry. All data is synthetic.
import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError } from "./api/client";
import { useSession } from "./session";

export type Load<T> =
  | { state: "loading"; reload: () => void }
  | { state: "error"; error: ApiError; reload: () => void }
  | { state: "done"; data: T; reload: () => void };

export function useLoad<T>(load: () => Promise<T>, deps: unknown[]): Load<T> {
  const { lost } = useSession();
  const [result, setResult] = useState<
    { state: "loading" } | { state: "error"; error: ApiError } | { state: "done"; data: T }
  >({ state: "loading" });
  const [attempt, setAttempt] = useState(0);
  const loadedFor = useRef<string | null>(null);
  const reload = useCallback(() => setAttempt((n) => n + 1), []);

  useEffect(() => {
    let current = true;
    const key = JSON.stringify(deps);
    // Reloading the same thing keeps what is shown; anything else starts empty (D-092).
    const same = loadedFor.current === key;
    loadedFor.current = key;
    setResult((shown) => (same && shown.state === "done" ? shown : { state: "loading" }));
    load().then(
      (data) => current && setResult({ state: "done", data }),
      (error: unknown) => {
        if (!current) return;
        const failure =
          error instanceof ApiError ? error : new ApiError(String(error), 0);
        if (failure.message === "You are signed out. Sign in again.") lost();
        setResult({ state: "error", error: failure });
      },
    );
    return () => {
      current = false;
    };
  }, [...deps, attempt]);

  return { ...result, reload } as Load<T>;
}
