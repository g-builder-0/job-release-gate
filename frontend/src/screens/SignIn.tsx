import { useEffect, useState, type FormEvent } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { ApiError } from "../api/client";
import { Brand } from "../components/Brand";
import { ErrorBox } from "../components/States";
import { homeFor } from "../routes";
import { useSession } from "../session";

export function SignIn() {
  const { user, checked, signIn } = useSession();
  const navigate = useNavigate();
  const from = (useLocation().state as { from?: string } | null)?.from;
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    document.title = "Sign in · Job Release Gate";
  }, []);

  if (checked && user) return <Navigate to={from && from !== "/" ? from : homeFor(user)} replace />;

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const signedIn = await signIn(username, password);
      if (signedIn) navigate(from && from !== "/" ? from : homeFor(signedIn), { replace: true });
    } catch (failure) {
      setError(failure instanceof ApiError ? failure : new ApiError(String(failure), 0));
    } finally {
      setBusy(false);
    }
  };

  return (
    <main id="main" className="signin">
      <form onSubmit={submit} className="signin-card" aria-labelledby="signin-title">
        <Brand />
        <h1 id="signin-title">Job Release Gate</h1>
        <p className="question">Sign in to see which jobs can be released to the shop floor.</p>
        <label htmlFor="username">Username</label>
        <input
          id="username"
          autoComplete="username"
          value={username}
          onChange={(event) => setUsername(event.target.value)}
          required
        />
        <label htmlFor="password">Password</label>
        <input
          id="password"
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          required
        />
        {error && <ErrorBox error={error} />}
        <button type="submit" className="button primary" disabled={busy}>
          {busy ? "Signing in…" : "Sign in"}
        </button>
        <p className="footnote">All data is synthetic.</p>
      </form>
    </main>
  );
}
