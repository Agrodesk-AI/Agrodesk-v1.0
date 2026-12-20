"use client";

import { useCallback, useEffect, useState } from "react";
import { useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ErrorState, LoadingSkeleton } from "@/components/ui/screen-state";
import { apiJson } from "@/lib/api";
import { FARMER_APPEAL_PATH, type AppealIn, type AppealOut } from "@/lib/generated/farmer-sprint";

export function FarmerAppeal({ canAppeal }: { canAppeal: boolean }) {
  const t = useTranslations("appeal");
  const [appeal, setAppeal] = useState<AppealOut | null>();
  const [failed, setFailed] = useState(false);
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [submitFailed, setSubmitFailed] = useState(false);

  const load = useCallback(async () => {
    setFailed(false);
    try {
      setAppeal(await apiJson.get<AppealOut | null>(FARMER_APPEAL_PATH));
    } catch {
      setFailed(true);
    }
  }, []);
  useEffect(() => { void load(); }, [load]);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (busy || reason.trim().length < 10) return;
    setBusy(true);
    setSubmitFailed(false);
    try {
      const body: AppealIn = { reason };
      await apiJson.post(FARMER_APPEAL_PATH, body);
      setReason("");
      await load();
    } catch {
      setSubmitFailed(true);
    } finally {
      setBusy(false);
    }
  }

  if (failed) return <ErrorState onRetry={load} />;
  if (!canAppeal && !appeal) return null;
  if (appeal === undefined) return <LoadingSkeleton />;

  return (
    <Card className="mt-3 space-y-3">
      <h2 className="font-semibold">{t("title")}</h2>
      {appeal && <p role="status">{t(appeal.decision ?? "pending")}</p>}
      {appeal?.review_note && <p className="whitespace-pre-wrap break-words text-sm">{appeal.review_note}</p>}
      {canAppeal && (!appeal || appeal.decision) && (
        <form className="space-y-2" onSubmit={submit}>
          <label className="block space-y-1">
            <span className="text-sm">{t("reason")}</span>
            <textarea
              className="min-h-24 w-full rounded-xl border border-border bg-surface p-3"
              maxLength={2000}
              value={reason}
              onChange={(event) => setReason(event.target.value)}
            />
          </label>
          <Button type="submit" disabled={busy || reason.trim().length < 10}>{t("submit")}</Button>
          {submitFailed && <p role="alert" className="text-sm text-danger">{t("saveError")}</p>}
        </form>
      )}
    </Card>
  );
}
