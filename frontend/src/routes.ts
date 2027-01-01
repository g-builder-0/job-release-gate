// The screens, and each role's home screen (D-067). All data is synthetic.
import type { Role, SessionUser } from "./api/types";

export const SCREENS = [
  { path: "/board", label: "Release board", role: "production_supervisor" },
  { path: "/work-centers", label: "Work centers", role: "production_supervisor" },
  { path: "/shortages", label: "Shortages", role: "buyer" },
  { path: "/updates", label: "Delivery updates", role: "buyer" },
  { path: "/reviews", label: "Substitution reviews", role: "engineer" },
  { path: "/data", label: "Data problems", role: "data_technician" },
  { path: "/receiving", label: "Receiving", role: "warehouse" },
  { path: "/backlog", label: "Backlog", role: "planner" },
  { path: "/timeline", label: "Delivery timeline", role: "planner" },
  { path: "/rules", label: "Rules", role: "rule_approver" },
] as const satisfies readonly { path: string; label: string; role: Role }[];

/** Home order (D-067); typed so every role has a home. */
const HOME_ORDER: Record<Role, number> = {
  data_technician: 0,
  buyer: 1,
  engineer: 2,
  production_supervisor: 3,
  warehouse: 4,
  planner: 5,
  rule_approver: 6,
};

export function homeFor(user: SessionUser): string {
  const first = [...user.roles].sort((a, b) => HOME_ORDER[a] - HOME_ORDER[b])[0];
  return SCREENS.find((screen) => screen.role === first)?.path ?? "/board";
}

/** Roles that may propose a substitute (D-059) and decide one (Slice 4). */
export const REQUESTERS: Role[] = ["buyer", "planner", "production_supervisor"];
export const DECIDERS: Role[] = ["engineer"];
/** The one role that may set how long a step that ran over still needs (D-168). */
export const DAY_SETTERS: Role[] = ["production_supervisor"];
export const RULE_APPROVERS: Role[] = ["rule_approver"];
