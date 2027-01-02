// Routes and the frame around every screen. All data is synthetic.
import { useState, type FormEvent, type ReactNode } from "react";
import { Link, Navigate, NavLink, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { AsOfProvider, useAsOf } from "./asOf";
import { Brand } from "./components/Brand";
import { useLastImport } from "./components/LastImport";
import { Backlog } from "./screens/Backlog";
import { Board } from "./screens/Board";
import { DataProblems } from "./screens/DataProblems";
import { DeliveryTimeline } from "./screens/DeliveryTimeline";
import { DeliveryUpdates } from "./screens/DeliveryUpdates";
import { JobScreen } from "./screens/Job";
import { Receiving } from "./screens/Receiving";
import { Review } from "./screens/Review";
import { Reviews } from "./screens/Reviews";
import { Rules } from "./screens/Rules";
import { Shortages } from "./screens/Shortages";
import { SignIn } from "./screens/SignIn";
import { WorkCenters } from "./screens/WorkCenters";
import { homeFor, SCREENS } from "./routes";
import { SessionProvider, useSession } from "./session";
import { words } from "./status";
import { useWaiting, WaitingProvider } from "./waiting";

function RequireSignIn({ children }: { children: ReactNode }) {
  const { user, checked } = useSession();
  const location = useLocation();
  if (!checked) return <p className="loading" role="status">Checking who is signed in…</p>;
  if (!user) return <Navigate to="/signin" replace state={{ from: location.pathname }} />;
  return <>{children}</>;
}

function Home() {
  const { user } = useSession();
  return <Navigate to={user ? homeFor(user) : "/signin"} replace />;
}

function JobBox() {
  const navigate = useNavigate();
  const [value, setValue] = useState("");
  const go = (event: FormEvent) => {
    event.preventDefault();
    const job = value.trim();
    if (job) navigate(`/jobs/${encodeURIComponent(job)}`);
  };
  return (
    <form className="job-box" onSubmit={go} role="search">
      <label htmlFor="job-box">Job number</label>
      <input
        id="job-box"
        value={value}
        onChange={(event) => setValue(event.target.value)}
        autoComplete="off"
      />
    </form>
  );
}

function AsOfField() {
  const { asOf, isToday, setAsOf } = useAsOf();
  return (
    <div className="as-of">
      <label htmlFor="as-of">As of</label>
      <input id="as-of" type="date" value={asOf} onChange={(event) => setAsOf(event.target.value)} />
      {isToday && <span className="as-of-today">Today</span>}
    </div>
  );
}

/** Says that the screens show another day, so nobody reads it as today (D-187). */
function NotTodayNotice() {
  const { asOf, isToday, backToToday } = useAsOf();
  if (isToday) return null;
  return (
    <div className="not-today" role="note" aria-label="Date">
      <span>Showing {asOf}, not today.</span>
      <button type="button" className="button secondary small" onClick={backToToday}>
        Back to today
      </button>
    </div>
  );
}

function Frame({ children }: { children: ReactNode }) {
  const { user, signOut } = useSession();
  const navigate = useNavigate();
  const { counts } = useWaiting();
  const lastImport = useLastImport();
  return (
    <div className="frame">
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <header className="sidebar">
        <Link to="/" className="brand">
          <Brand />
          Job Release Gate
        </Link>
        <nav aria-label="Screens">
          {SCREENS.map((screen) => {
            const count = counts[screen.path];
            return (
              <NavLink key={screen.path} to={screen.path}>
                <span className="nav-label">{screen.label}</span>
                {!!count && (
                  <>
                    {" "}
                    <span className={`nav-count${user?.roles.includes(screen.role) ? " mine" : ""}`}>{count}</span>{" "}
                    <span className="visually-hidden">waiting</span>
                  </>
                )}
              </NavLink>
            );
          })}
        </nav>
      </header>
      <div className="content">
        <div className="toolbar">
          <JobBox />
          <AsOfField />
          <span className="last-import">{lastImport}</span>
          <div className="user">
            <strong>{user?.username}</strong>
            <span className="user-roles">{words((user?.roles ?? []).join(", "))}</span>
          </div>
          <button
            type="button"
            className="button secondary small"
            onClick={() => signOut().then(() => navigate("/signin"))}
          >
            Sign out
          </button>
        </div>
        <main id="main">
          <NotTodayNotice />
          {children}
        </main>
        <footer className="footer">
          All data is synthetic.
          {/* The full-screen board hides the top bar, so its time shows here instead. */}
          <span className="last-import">{lastImport}</span>
        </footer>
      </div>
    </div>
  );
}

function Screens() {
  const signedIn = (screen: ReactNode) => (
    <RequireSignIn>
      <Frame>{screen}</Frame>
    </RequireSignIn>
  );
  return (
    <Routes>
      <Route path="/signin" element={<SignIn />} />
      <Route path="/" element={<RequireSignIn><Home /></RequireSignIn>} />
      <Route path="/board" element={signedIn(<Board />)} />
      <Route path="/jobs/:jobNumber" element={signedIn(<JobScreen />)} />
      <Route path="/work-centers" element={signedIn(<WorkCenters />)} />
      <Route path="/shortages" element={signedIn(<Shortages />)} />
      <Route path="/updates" element={signedIn(<DeliveryUpdates />)} />
      <Route path="/reviews" element={signedIn(<Reviews />)} />
      <Route path="/reviews/:id" element={signedIn(<Review />)} />
      <Route path="/data" element={signedIn(<DataProblems />)} />
      <Route path="/receiving" element={signedIn(<Receiving />)} />
      <Route path="/backlog" element={signedIn(<Backlog />)} />
      <Route path="/timeline" element={signedIn(<DeliveryTimeline />)} />
      <Route path="/rules" element={signedIn(<Rules />)} />
      <Route path="*" element={signedIn(<p className="empty">No screen here. Pick one above.</p>)} />
    </Routes>
  );
}

export function App() {
  return (
    <SessionProvider>
      <AsOfProvider>
        <WaitingProvider>
          <Screens />
        </WaitingProvider>
      </AsOfProvider>
    </SessionProvider>
  );
}
