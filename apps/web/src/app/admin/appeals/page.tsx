"use client";

import { useCallback, useEffect, useState } from "react";
import { useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty";
import { ErrorState, LoadingSkeleton } from "@/components/ui/screen-state";
import { ApiError, apiJson } from "@/lib/api";
import {
  ADMIN_APPEAL_DECISION_PATH, ADMIN_APPEALS_PATH, type AdminAppealOut, type AppealDecisionIn,
} from "@/lib/generated/farmer-sprint";

export default function AppealsPage() {
  const t = useTranslations("appeal");
  const [reviewed, setReviewed] = useState(false);
  return (
    <div className="space-y-3">
      <h1 className="text-xl font-semibold">{t("queue")}</h1>
      <div className="flex gap-2">
        <Button aria-pressed={!reviewed} variant={reviewed ? "outline" : "primary"} onClick={() => setReviewed(false)}>{t("pending")}</Button>
        <Button aria-pressed={reviewed} variant={reviewed ? "primary" : "outline"} onClick={() => setReviewed(true)}>{t("reviewed")}</Button>
      </div>
      <AppealQueue key={String(reviewed)} reviewed={reviewed} />
    </div>
  );
}

function AppealQueue({ reviewed }: { reviewed: boolean }) {
  const t = useTranslations("appeal");
  const [items, setItems] = useState<AdminAppealOut[] | null>(null);
  const [failed, setFailed] = useState(false);
  const load = useCallback(async () => {
    setFailed(false);
    setItems(null);
    try {
      setItems(await apiJson.get<AdminAppealOut[]>(ADMIN_APPEALS_PATH + (reviewed ? "?status=reviewed" : "")));
    } catch {
      setFailed(true);
    }
  }, [reviewed]);
  useEffect(() => { void load(); }, [load]);

  return (
    <>
      {failed ? <ErrorState onRetry={load} /> : items === null ? <LoadingSkeleton /> :
        items.length === 0 ? <EmptyState title={t("empty")} /> :
          items.map((item) => <AppealReview key={item.id} item={item} onReviewed={load} />)}
    </>
  );
}

function AppealReview({ item, onReviewed }: { item: AdminAppealOut; onReviewed: () => Promise<void> }) {
  const t = useTranslations("appeal");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<"statusChanged" | "saveError">();
  const disabled = busy || note.trim().length < 3;

  async function review(decision: AppealDecisionIn["decision"]) {
    if (disabled) return;
    setBusy(true);
    setError(undefined);
    try {
      const body: AppealDecisionIn = { decision, note };
      await apiJson.post(ADMIN_APPEAL_DECISION_PATH.replace("{appeal_id}", item.id), body);
      await onReviewed();
    } catch (failure) {
      setError(failure instanceof ApiError && failure.code === "farmer_status_changed" ? "statusChanged" : "saveError");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card className="space-y-2">
      <h2 className="font-semibold">{item.farmer_name}</h2>
      <p className="text-sm text-muted">{t(item.farmer_status === "warned" ? "warned" : "suspended")}</p>
      <p className="whitespace-pre-wrap break-words">{item.reason}</p>
      {item.decision ? (
        <>
          <p className="font-medium">{t(item.decision)}</p>
          <p className="whitespace-pre-wrap break-words text-sm">{item.review_note}</p>
        </>
      ) : (
        <>
          <label className="block space-y-1">
            <span className="text-sm">{t("decisionReason")}</span>
            <textarea className="min-h-20 w-full rounded-xl border border-border bg-surface p-3"
              value={note} maxLength={1000} onChange={(event) => setNote(event.target.value)} />
          </label>
          <div className="flex flex-wrap gap-2">
            <Button disabled={disabled} onClick={() => void review("reinstate")}>{t("restoreAction")}</Button>
            <Button variant="outline" disabled={disabled} onClick={() => void review("uphold")}>{t("upholdAction")}</Button>
          </div>
          {error && <p role="alert" className="text-sm text-danger">{t(error)}</p>}
        </>
      )}
    </Card>
  );
}
