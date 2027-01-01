// A stand-in server for component tests. All data is synthetic.
import { render } from "@testing-library/react";
import type { ReactElement } from "react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { vi } from "vitest";
import type { Role } from "../api/types";
import { AsOfProvider } from "../asOf";
import { SessionProvider } from "../session";

export type Handler = (request: Request) => Response | Promise<Response>;

export function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

/** Answer requests by path ("GET /api/verdicts/"); anything else is a test error. */
export function serve(routes: Record<string, Handler>, roles: Role[] = []) {
  const calls: string[] = [];
  const all: Record<string, Handler> = {
    "GET /api/session/": () => json({ user: { username: "tester", roles } }),
    "GET /api/last-import/": () => json({ imported_at: "2027-01-04T12:00:00Z" }),
    ...routes,
  };
  vi.stubGlobal("fetch", async (request: Request) => {
    const key = `${request.method} ${new URL(request.url).pathname}`;
    calls.push(key);
    const handler = all[key];
    if (!handler) throw new Error(`No test route for ${key}`);
    return handler(request);
  });
  return calls;
}

export function renderAt(path: string, routes: { path: string; element: ReactElement }[]) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <SessionProvider>
        <AsOfProvider>
          <Routes>
            {routes.map((route) => (
              <Route key={route.path} path={route.path} element={route.element} />
            ))}
          </Routes>
        </AsOfProvider>
      </SessionProvider>
    </MemoryRouter>,
  );
}

export const never: Handler = () => new Promise<Response>(() => undefined);
