// Words for the Delivery updates screen (Slice 11). All data is synthetic.
import type { DeliveryStatus, DeliveryUpdate, JobChange } from "../api/types";
import { date, moment } from "../format";
import { words } from "../status";

export function describeEvent(update: DeliveryUpdate): string {
  switch (update.event) {
    case "new_date":
      return `New date: ${date(update.date)}`;
    case "shipped":
      return `Shipped, expected ${date(update.date)}`;
    case "arrived":
      return `Arrived ${date(update.date)}`;
    default:
      return "Could not be read";
  }
}

export function describeChange(change: JobChange): string {
  const ships = `ships ${change.after_ship_date ?? "no date"}, was ${change.before_ship_date ?? "no date"}`;
  return change.before_verdict === change.after_verdict
    ? ships
    : `${ships}; ${words(change.before_verdict)} → ${words(change.after_verdict)}`;
}

export type Connection = { tone: "good" | "bad"; label: string; detail: string };

/** Green with a check mark when updates are received; red when they are refused (D-120). */
export function connection(status: DeliveryStatus): Connection {
  if (!status.configured) {
    return {
      tone: "bad",
      label: "Not set up",
      detail: "Updates are refused until the JRG_DELIVERY_UPDATE_SECRET environment variable is set on the server.",
    };
  }
  const detail = status.last_received_at ? `Last message ${moment(status.last_received_at)}.` : "No messages yet.";
  return { tone: "good", label: "Receiving updates", detail };
}

/** The latest messages and every failed one, each once, newest first (D-120). */
export function messages(recent: DeliveryUpdate[], failed: DeliveryUpdate[]): DeliveryUpdate[] {
  const shown = new Set(recent.map((u) => u.id));
  return [...recent, ...failed.filter((u) => !shown.has(u.id))].sort(
    (a, b) => b.received_at.localeCompare(a.received_at) || b.id - a.id,
  );
}
