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

export function connection(status: DeliveryStatus): string {
  if (!status.configured) {
    return "Not set up. Every update is refused until the JRG_DELIVERY_UPDATE_SECRET environment variable is set on the server.";
  }
  if (!status.last_received_at) return "Set up. No messages yet.";
  return `Set up. Last message received ${moment(status.last_received_at)}.`;
}
