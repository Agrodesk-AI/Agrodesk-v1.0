import { addDays, startOfDay } from "date-fns";
import { formatInTimeZone } from "date-fns-tz";
import { useTranslations } from "next-intl";
import { useCallback } from "react";

const TZ = "Asia/Kolkata";

export function fmtDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  return formatInTimeZone(new Date(iso), TZ, "d MMM, h:mm a");
}

export function fmtTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  return formatInTimeZone(new Date(iso), TZ, "h:mm a");
}

/** Locale-aware relative time: "2 minutes ago" / "2 मिनट पहले" / "2 मिनिटांपूर्वी" */
export function useRelativeTime() {
  const t = useTranslations("time");
  return useCallback(
    (iso: string | null | undefined): string => {
      if (!iso) return "—";
      const mins = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 60000));
      if (mins < 1) return t("justNow");
      if (mins < 60) return t("minutesAgo", { n: mins });
      const hours = Math.round(mins / 60);
      if (hours < 48) return t("hoursAgo", { n: hours });
      const days = Math.round(hours / 24);
      if (days < 14) return t("daysAgo", { n: days });
      const weeks = Math.round(days / 7);
      if (weeks < 9) return t("weeksAgo", { n: weeks });
      return t("monthsAgo", { n: Math.round(days / 30) });
    },
    [t],
  );
}

/** Compact locale-aware relative time for tight UI: "2m" / "3h" / "5d" */
export function useRelativeShort() {
  const t = useTranslations("time");
  return useCallback(
    (iso: string | null | undefined): string => {
      if (!iso) return "—";
      const mins = Math.max(1, Math.round((Date.now() - new Date(iso).getTime()) / 60000));
      if (mins < 60) return t("minutesShort", { n: mins });
      const h = Math.round(mins / 60);
      if (h < 48) return t("hoursShort", { n: h });
      return t("daysShort", { n: Math.round(h / 24) });
    },
    [t],
  );
}

export function nextActionPresets(): { label: string; value: () => string }[] {
  const now = () => new Date();
  const at = (d: Date, h = 10) => {
    const x = new Date(d);
    x.setHours(h, 0, 0, 0);
    return x.toISOString();
  };
  return [
    { label: "Today 6pm", value: () => { const d = now(); d.setHours(18, 0, 0, 0); return d.toISOString(); } },
    { label: "Tomorrow 10am", value: () => at(addDays(startOfDay(now()), 1)) },
    { label: "In 3 days", value: () => at(addDays(startOfDay(now()), 3)) },
    { label: "Next week", value: () => at(addDays(startOfDay(now()), 7)) },
  ];
}

export function fmtPhone(phone: string): string {
  // E.164 + readable for +91: "+91 98765 43210"
  if (phone.startsWith("+91") && phone.length === 13) {
    return `${phone.slice(0, 3)} ${phone.slice(3, 8)} ${phone.slice(8)}`;
  }
  return phone;
}
