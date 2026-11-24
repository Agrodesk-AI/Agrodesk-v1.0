const inr = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  maximumFractionDigits: 0,
});

/** "150000.00" -> "₹1,50,000" (Indian grouping, whole rupees). */
export function fmtInr(v: string | number | null | undefined): string {
  if (v === null || v === undefined || v === "") return "—";
  return inr.format(Number(v));
}

/** Today's date in IST as YYYY-MM-DD (for <input type="date"> defaults). */
export function todayIst(): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata" }).format(new Date());
}

export function addDaysIso(isoDate: string, days: number): string {
  const d = new Date(`${isoDate}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}

/** "2026-11-24" -> "24 Nov" */
export function fmtDay(isoDate: string | null | undefined): string {
  if (!isoDate) return "—";
  const d = new Date(`${isoDate}T00:00:00Z`);
  return d.toLocaleDateString("en-IN", { day: "numeric", month: "short", timeZone: "UTC" });
}

/** Badge tone for a due's ageing bucket. */
export function bucketTone(b: string): "default" | "danger" | "warm" | "dead" {
  if (b === "61_90" || b === "90_plus") return "danger";
  if (b === "31_60" || b === "0_30") return "warm";
  if (b === "closed") return "dead";
  return "default";
}
