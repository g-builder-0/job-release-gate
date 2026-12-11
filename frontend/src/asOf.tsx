// The evaluation date every screen uses (D-074). All data is synthetic.
import { createContext, useContext, useState, type ReactNode } from "react";

const KEY = "jrg-as-of";
const DATE = /^\d{4}-\d{2}-\d{2}$/;

export function today(): string {
  const now = new Date();
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}

function initial(): string {
  const fromAddress = new URLSearchParams(window.location.search).get("as_of");
  if (fromAddress && DATE.test(fromAddress)) {
    sessionStorage.setItem(KEY, fromAddress);
    return fromAddress;
  }
  const kept = sessionStorage.getItem(KEY);
  return kept && DATE.test(kept) ? kept : today();
}

const AsOfContext = createContext<{ asOf: string; setAsOf: (value: string) => void } | null>(null);

export function AsOfProvider({ children }: { children: ReactNode }) {
  const [asOf, setState] = useState(initial);
  const setAsOf = (value: string) => {
    if (!DATE.test(value)) return;
    sessionStorage.setItem(KEY, value);
    setState(value);
  };
  return <AsOfContext.Provider value={{ asOf, setAsOf }}>{children}</AsOfContext.Provider>;
}

export function useAsOf() {
  const state = useContext(AsOfContext);
  if (!state) throw new Error("useAsOf needs an AsOfProvider.");
  return state;
}
