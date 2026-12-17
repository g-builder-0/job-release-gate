// Display helpers. All data is synthetic.

/** A decimal quantity from the API without trailing zeros: "4.000" becomes "4". */
export function quantity(value: string): string {
  return value.includes(".") ? value.replace(/\.?0+$/, "") : value;
}

/** A date or "not known". Dates stay in the API's YYYY-MM-DD form. */
export function date(value: string | null | undefined): string {
  return value ?? "not known";
}

/**
 * A purchase-order line's date: the supplier's date, or, when the supplier has not confirmed one,
 * the date the buyer requested (Slice 13, D-129).
 */
export function supplyDate(value: string | null | undefined, requested: string | null | undefined): string {
  if (value) return value;
  return requested ? `not confirmed, requested ${requested}` : "not known";
}

/** A date and time from the API in the reader's local time, to the minute. */
export function moment(value: string | null | undefined): string {
  if (!value) return "";
  const d = new Date(value);
  const pad = (n: number) => String(n).padStart(2, "0");
  // Local time, named by its zone, such as CST, so no time on screen is in an unnamed zone (D-128).
  const zone = new Intl.DateTimeFormat("en-US", { timeZoneName: "short" })
    .formatToParts(d)
    .find((part) => part.type === "timeZoneName")?.value;
  const time = `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
  return zone ? `${time} ${zone}` : time;
}

export function amps(value: number | null | undefined): string {
  return value == null ? "unknown" : `${value.toLocaleString("en-US")} A`;
}
