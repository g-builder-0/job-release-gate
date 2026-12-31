// The evaluation date every screen uses: today, unless someone picked another date (D-187).
// All data is synthetic.
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";

const KEY = "jrg-as-of";
const DATE = /^\d{4}-\d{2}-\d{2}$/;
const CHECK_MS = 60_000;

export function today(): string {
  const now = new Date();
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}

/** Keep a picked date for this tab. Today's date is the same as no pick (D-188). */
function keep(value: string | null): string | null {
  const picked = value && DATE.test(value) && value !== today() ? value : null;
  if (picked) sessionStorage.setItem(KEY, picked);
  else sessionStorage.removeItem(KEY);
  return picked;
}

function initial(): string | null {
  const fromAddress = new URLSearchParams(window.location.search).get("as_of");
  return keep(fromAddress && DATE.test(fromAddress) ? fromAddress : sessionStorage.getItem(KEY));
}

/** Drop the date from the address, so a reload does not bring it back. */
function clearAddress() {
  const url = new URL(window.location.href);
  if (!url.searchParams.has("as_of")) return;
  url.searchParams.delete("as_of");
  window.history.replaceState(window.history.state, "", url);
}

type AsOf = {
  asOf: string;
  isToday: boolean;
  /** For a sentence: "today, 2027-01-04", or only the date when it is not today. */
  asOfText: string;
  setAsOf: (value: string) => void;
  backToToday: () => void;
};
const AsOfContext = createContext<AsOf | null>(null);

export function AsOfProvider({ children }: { children: ReactNode }) {
  const [picked, setPicked] = useState(initial);
  const [day, setDay] = useState(today);

  useEffect(() => {
    const check = () => setDay(today());
    const timer = window.setInterval(check, CHECK_MS);
    // Browsers slow the timers of a hidden tab, so check again when it is shown.
    document.addEventListener("visibilitychange", check);
    return () => {
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", check);
    };
  }, []);

  const pick = (value: string | null) => {
    clearAddress();
    setDay(today());
    setPicked(keep(value));
  };
  const asOf = picked ?? day;
  const isToday = asOf === day;
  const value = {
    asOf,
    isToday,
    asOfText: isToday ? `today, ${asOf}` : asOf,
    setAsOf: (chosen: string) => DATE.test(chosen) && pick(chosen),
    backToToday: () => pick(null),
  };
  return <AsOfContext.Provider value={value}>{children}</AsOfContext.Provider>;
}

export function useAsOf() {
  const state = useContext(AsOfContext);
  if (!state) throw new Error("useAsOf needs an AsOfProvider.");
  return state;
}
