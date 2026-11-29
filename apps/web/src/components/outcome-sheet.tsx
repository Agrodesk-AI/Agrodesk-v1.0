"use client";

import { useEffect, useMemo, useState } from "react";
import { useTranslations } from "next-intl";
import { apiJson, QueuedError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Sheet } from "@/components/ui/sheet";
import { cn } from "@/lib/utils";
import { fmtDateTime } from "@/lib/dates";
import { todayIst } from "@/lib/money";
import type { Outcome, Task } from "@/lib/types";

const OUTCOMES: Record<string, Outcome[]> = {
  follow_up: [
    "not_picked", "interested", "visit_planned", "price_issue", "bought_elsewhere", "not_interested",
  ],
  service_reminder: ["booked", "not_picked", "not_needed", "sold_tractor"],
  dues_followup: ["promised_to_pay", "paid", "not_picked", "refused", "dispute"],
  stock_match: ["interested", "not_interested", "not_picked"],
};

interface Suggest { outcome: string; next_action_at: string | null; }

export function OutcomeSheet({
  task, onDone, onCancel,
}: { task: Task; onDone(outcome?: Outcome): void; onCancel(): void }) {
  const t = useTranslations("outcome");
  const common = useTranslations("common");
  const [picked, setPicked] = useState<Outcome | null>(null);
  const [suggested, setSuggested] = useState<Suggest | null>(null);
  const [override, setOverride] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [promiseDay, setPromiseDay] = useState("");
  const options = OUTCOMES[task.type] ?? OUTCOMES.follow_up;
  const needsDate = picked === "promised_to_pay";

  useEffect(() => {
    if (!picked) { setSuggested(null); return; }
    let aborted = false;
    (async () => {
      try {
        const s = await apiJson.get<Suggest>(`/v1/tasks/${task.id}/suggest?outcome=${picked}`);
        if (!aborted) setSuggested(s);
      } catch {
        if (!aborted) setSuggested(null);
      }
    })();
    return () => { aborted = true; };
  }, [picked, task.id]);

  const effectiveNext = useMemo(() => {
    // a promise date is the customer's day; follow up at 10:00 IST that day
    if (needsDate) return promiseDay ? `${promiseDay}T10:00:00+05:30` : null;
    return override ?? suggested?.next_action_at ?? null;
  }, [needsDate, promiseDay, override, suggested]);

  async function submit() {
    if (!picked) return;
    setBusy(true);
    setError(null);
    try {
      const body: Record<string, unknown> = { outcome: picked };
      if (effectiveNext) body.next_action_at = effectiveNext;
      await apiJson.post(`/v1/tasks/${task.id}/outcome`, body);
      onDone(picked);
    } catch (e) {
      if (e instanceof QueuedError) { onDone(); return; }
      setError(e instanceof Error ? e.message : "error");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Sheet open onOpenChange={(o) => !o && onCancel()} title={t("title")}>
      <div className="grid grid-cols-2 gap-2">
        {options.map((o) => (
          <button
            key={o}
            onClick={() => { setPicked(o); setOverride(null); }}
            className={cn(
              "rounded-xl border px-3 py-3 text-sm",
              picked === o ? "border-primary bg-primary/10 text-primary" : "border-border",
            )}
          >
            {t(`options.${o}`)}
          </button>
        ))}
      </div>
      {needsDate && (
        <label className="mt-4 block space-y-1">
          <span className="text-xs text-muted">{t("promiseDate")}</span>
          <input
            type="date"
            min={todayIst()}
            value={promiseDay}
            onChange={(e) => setPromiseDay(e.target.value)}
            className="h-11 w-full rounded-xl border border-border bg-surface px-3"
            data-testid="promise-date"
          />
        </label>
      )}
      {picked === "paid" && task.due_id && (
        <p className="mt-4 rounded-xl bg-secondary/10 px-3 py-2 text-xs">{t("paidHint")}</p>
      )}
      {picked && !needsDate && suggested && suggested.next_action_at && (
        <div className="mt-4 rounded-xl bg-secondary/10 px-3 py-2 text-xs">
          <span className="text-muted">Suggested next: </span>
          <span className="font-medium">{fmtDateTime(suggested.next_action_at)}</span>
        </div>
      )}
      {error && <p className="mt-2 text-sm text-danger">{error}</p>}
      <Button onClick={submit} disabled={!picked || busy || (needsDate && !promiseDay)} className="mt-4 w-full" size="lg">
        {busy ? common("saving") : common("save")}
      </Button>
    </Sheet>
  );
}
