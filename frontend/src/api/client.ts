// The one module that talks to the server (CLAUDE.md section 5). All data is synthetic.
import createClient, { type Middleware } from "openapi-fetch";
import type { paths } from "./schema";

/** A failed request, with a message a person can act on. */
export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly reasons: string[] = [],
    /** Set when the job asked for is not open, such as "released" (Slice 14, D-142). */
    readonly jobStatus?: string,
  ) {
    super(message);
  }

  /** Whether asking again could give a different answer: no answer at all, or a server fault. */
  get retryable(): boolean {
    return this.status === 0 || this.status >= 500;
  }
}

function cookie(name: string): string | undefined {
  return document.cookie
    .split("; ")
    .find((part) => part.startsWith(`${name}=`))
    ?.slice(name.length + 1);
}

// Django checks the CSRF token on every change; the session endpoint sets the cookie.
const csrf: Middleware = {
  onRequest({ request }) {
    if (request.method !== "GET") {
      const token = cookie("csrftoken");
      if (token) request.headers.set("X-CSRFToken", decodeURIComponent(token));
    }
    return request;
  },
};

export const api = createClient<paths>({
  baseUrl: typeof window === "undefined" ? "http://localhost" : window.location.origin,
  credentials: "same-origin",
  // Looked up on each call, so tests can stand in for the server.
  fetch: (request: Request) => globalThis.fetch(request),
});
api.use(csrf);

const NOT_SIGNED_IN = "Authentication credentials were not provided.";

/** The server's own message, in plain words where the server gave structured errors. */
export function messageFor(status: number, body: unknown): string {
  if (body && typeof body === "object") {
    const record = body as Record<string, unknown>;
    if (typeof record.detail === "string") {
      if (record.detail === NOT_SIGNED_IN) return "You are signed out. Sign in again.";
      return record.detail;
    }
    const fields = Object.entries(record).flatMap(([field, value]) =>
      (Array.isArray(value) ? value : [value]).map((m) => `${field.replace(/_/g, " ")}: ${String(m)}`),
    );
    if (fields.length) return fields.join(" ");
  }
  return status >= 500
    ? `The server answered with status ${status}. Retry, and if it happens again, check the server log.`
    : `The server answered with status ${status}.`;
}

type Result<T> = { data?: T; error?: unknown; response: Response };

/** Unwrap an openapi-fetch result, turning any failure into an ApiError. */
export async function call<T>(request: Promise<Result<T>>): Promise<T> {
  let result: Result<T>;
  try {
    result = await request;
  } catch {
    throw new ApiError(
      "Could not reach the server. Check that it is running, then retry.",
      0,
    );
  }
  const { data, error, response } = result;
  if (!response.ok || data === undefined) {
    const reasons =
      error && typeof error === "object" && Array.isArray((error as { reasons?: unknown }).reasons)
        ? ((error as { reasons: string[] }).reasons)
        : [];
    const jobStatus =
      error && typeof error === "object" && typeof (error as { job_status?: unknown }).job_status === "string"
        ? (error as { job_status: string }).job_status
        : undefined;
    throw new ApiError(messageFor(response.status, error), response.status, reasons, jobStatus);
  }
  return data;
}
