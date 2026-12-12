"use client";

import { useEffect, useState } from "react";
import { useTranslations } from "next-intl";
import { Bot } from "lucide-react";
import { apiJson } from "@/lib/api";
import { Card } from "@/components/ui/card";
import { cn } from "@/lib/utils";
import type { AgentMetrics, Role } from "@/lib/types";

/** Mitra on/off (owner only) and a small metrics card for the dealership. */
export function MitraSettings({ role }: { role: Role }) {
  const t = useTranslations("mitra");
  const [enabled, setEnabled] = useState<boolean | null>(null);
  const [m, setM] = useState<AgentMetrics | null>(null);
  const [busy, setBusy] = useState(false);
  const isOwner = role === "owner";

  useEffect(() => {
    apiJson.get<{ enabled: boolean }>("/v1/dealer/agent").then((r) => setEnabled(r.enabled));
    apiJson.get<AgentMetrics>("/v1/dealer/agent/metrics?days=7").then(setM);
  }, []);

  async function set(value: boolean) {
    setBusy(true);
    try {
      const r = await apiJson.put<{ enabled: boolean }>("/v1/dealer/agent", { enabled: value });
      setEnabled(r.enabled);
    } finally {
      setBusy(false);
    }
  }

  const pct = (v: number | null) => (v == null ? "—" : `${Math.round(v * 100)}%`);
  const secs = (v: number | null) => (v == null ? "—" : t("seconds", { value: Math.round(v) }));

  return (
    <Card className="mt-4 space-y-3" data-testid="mitra-settings">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="flex items-center gap-2 font-medium"><Bot className="h-4 w-4" /> {t("settingsTitle")}</p>
          <p className="mt-1 text-xs text-muted">{t("settingsBody")}</p>
        </div>
        {enabled !== null && (
          <div className="flex shrink-0 overflow-hidden rounded-full border border-border text-sm">
            {[true, false].map((v) => (
              <button
                key={String(v)}
                disabled={!isOwner || busy}
                onClick={() => set(v)}
                className={cn(
                  "px-3 py-1",
                  enabled === v ? "bg-primary text-primary-fg" : "text-muted",
                  !isOwner && "cursor-not-allowed",
                )}
                data-testid={v ? "mitra-on" : "mitra-off"}
              >
                {v ? t("on") : t("off")}
              </button>
            ))}
          </div>
        )}
      </div>
      {!isOwner && <p className="text-xs text-muted">{t("ownerOnly")}</p>}

      {m && (
        <div>
          <p className="mb-2 text-xs text-muted">{t("metricsTitle", { days: m.days })}</p>
          <dl className="grid grid-cols-2 gap-2 text-sm">
            <Stat label={t("runs")} value={String(m.runs)} />
            <Stat label={t("replyTime")} value={secs(m.reply_seconds_p50)} />
            <Stat label={t("handoffRate")} value={pct(m.handoff_rate)} />
            <Stat label={t("guardRate")} value={pct(m.guard_trip_rate)} />
            <Stat label={t("waiting")} value={String(m.leads_waiting_for_human)} />
            <Stat label={t("spend")} value={`$${m.cost_usd.toFixed(2)}`} />
          </dl>
        </div>
      )}
    </Card>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl bg-black/5 p-2">
      <dt className="text-xs text-muted">{label}</dt>
      <dd className="text-base font-semibold">{value}</dd>
    </div>
  );
}
