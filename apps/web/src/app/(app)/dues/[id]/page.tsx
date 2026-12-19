"use client";

import { ErrorState, LoadingSkeleton } from "@/components/ui/screen-state";
import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useTranslations } from "next-intl";
import { ArrowLeft, Download, Phone } from "lucide-react";
import { apiJson, apiRaw } from "@/lib/api";
import { authStore, decodePrincipal } from "@/lib/auth";
import { errText } from "@/lib/errors";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Chip } from "@/components/ui/chip";
import { Input } from "@/components/ui/input";
import { Sheet } from "@/components/ui/sheet";
import { fmtDateTime, fmtPhone } from "@/lib/dates";
import { bucketTone, fmtDay, fmtInr, todayIst } from "@/lib/money";
import type { DueDetail, PayMode } from "@/lib/types";

const MODES: PayMode[] = ["cash", "upi", "cheque", "bank", "other"];

export default function DueDetailPage() {
  const t = useTranslations("dues");
  const { id } = useParams<{ id: string }>();
  const [due, setDue] = useState<DueDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [paying, setPaying] = useState(false);
  const [writingOff, setWritingOff] = useState(false);
  const [amount, setAmount] = useState("");
  const [mode, setMode] = useState<PayMode>("cash");
  const [ref, setRef] = useState("");
  const [receivedOn, setReceivedOn] = useState(todayIst());
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const isOwner = decodePrincipal(authStore.access)?.role === "owner";

  const load = useCallback(async () => {
    setError(null);
    try {
      setDue(await apiJson.get<DueDetail>(`/v1/dues/${id}`));
    } catch (e) {
      setError(errText(t, e, "loadFailed"));
    }
  }, [id, t]);
  useEffect(() => {
    load();
  }, [load]);

  // Download a PDF receipt for a single payment
  async function downloadReceipt(paymentId: string) {
    const base = process.env.NEXT_PUBLIC_API_BASE || "/api/backend";
    const res = await apiRaw(`${base}/v1/dues/${id}/payments/${paymentId}/receipt.pdf`);
    if (!res.ok) return;
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `receipt-${paymentId.slice(0, 8)}.pdf`;
    a.click();
    URL.revokeObjectURL(url);
  }

  async function post(path: string, body: unknown, done: () => void) {
    setBusy(true);
    setError(null);
    try {
      setDue(await apiJson.post<DueDetail>(`/v1/dues/${id}/${path}`, body));
      done();
    } catch (e) {
      setError(errText(t, e));
    } finally {
      setBusy(false);
    }
  }

  if (error && !due) return <ErrorState message={error} onRetry={load} />;
  if (!due) return <LoadingSkeleton />;
  const open = due.status === "open";

  return (
    <div className="space-y-4 pb-4">
      <Link href="/dues" className="inline-flex items-center gap-1 text-sm text-muted">
        <ArrowLeft className="h-4 w-4" /> {t("title")}
      </Link>

      <Card className="space-y-3">
        <div className="flex items-start justify-between gap-3">
          <div>
            <p className="text-xs text-muted">{t(`kind.${due.kind}`)}</p>
            <h1 className="text-xl font-semibold">{due.customer_name}</h1>
            <p className="text-sm text-muted">{fmtPhone(due.customer_phone)}</p>
          </div>
          <a href={`tel:${due.customer_phone}`}>
            <Button variant="outline" size="sm"><Phone className="h-4 w-4" /> {t("call")}</Button>
          </a>
        </div>
        {due.description && <p className="text-sm">{due.description}</p>}
        <div className="flex items-end justify-between">
          <div>
            <p className="text-xs text-muted">{t("balance")}</p>
            <p className="text-3xl font-semibold tabular-nums" data-testid="due-balance">
              {fmtInr(due.balance)}
            </p>
            <p className="text-xs text-muted">{t("ofAmount", { amount: fmtInr(due.amount) })}</p>
          </div>
          <div className="flex flex-col items-end gap-1">
            <Badge tone={open ? bucketTone(due.bucket) : "dead"} data-testid="due-status">
              {open
                ? due.days_overdue > 0
                  ? t("daysOverdue", { n: due.days_overdue })
                  : t("dueOnDay", { day: fmtDay(due.due_on) })
                : t(`status.${due.status}`)}
            </Badge>
            {due.promised_on && open && (
              <Badge tone="primary">{t("promisedOn", { day: fmtDay(due.promised_on) })}</Badge>
            )}
            {due.disputed && <Badge tone="danger">{t("disputed")}</Badge>}
          </div>
        </div>
        <div className="grid grid-cols-2 gap-2 text-xs text-muted">
          <span>{t("assignedTo", { name: due.assigned_name ?? "—" })}</span>
          <span className="text-right">
            {t("lastContact", { time: fmtDateTime(due.last_contact_at) })}
          </span>
        </div>
        {due.service_job_id && (
          <Link href={`/service/${due.service_job_id}`} className="text-sm text-primary underline">
            {t("fromJob")}
          </Link>
        )}
        {due.write_off_reason && (
          <p className="text-sm text-muted">{t("writeOffReason")}: {due.write_off_reason}</p>
        )}
      </Card>

      {error && <p className="text-sm text-danger">{error}</p>}
      {open && (
        <div className="flex gap-2">
          <Button className="flex-1" onClick={() => setPaying(true)} data-testid="record-payment">
            {t("recordPayment")}
          </Button>
          {isOwner && (
            <Button variant="ghost" onClick={() => setWritingOff(true)}>{t("writeOff")}</Button>
          )}
        </div>
      )}

      <Card className="space-y-2">
        <h2 className="font-medium">{t("payments")}</h2>
        {due.payments.length === 0 ? (
          <p className="text-sm text-muted">{t("noPayments")}</p>
        ) : (
          <ul className="divide-y divide-border">
            {due.payments.map((p) => (
              <li key={p.id} className="flex items-center justify-between py-2 text-sm"
                data-testid="payment-row">
                <span>
                  {fmtDay(p.received_on)} · {t(`mode.${p.mode}`)}
                  {p.reference && <span className="text-muted"> · {p.reference}</span>}
                  <span className="block text-xs text-muted">{p.recorded_by_name ?? ""}</span>
                </span>
                <span className="flex items-center gap-2">
                  <span className="font-medium tabular-nums">{fmtInr(p.amount)}</span>
                  <button onClick={() => downloadReceipt(p.id)}
                    className="text-muted hover:text-primary" title={t("downloadReceipt")}>
                    <Download className="h-3.5 w-3.5" />
                  </button>
                </span>
              </li>
            ))}
          </ul>
        )}
      </Card>

      {paying && (
        <Sheet open onOpenChange={(o) => !o && setPaying(false)} title={t("recordPayment")}>
          <div className="space-y-3">
            <div className="flex gap-2">
              <Input inputMode="decimal" placeholder={t("amount")} value={amount} autoFocus
                onChange={(e) => setAmount(e.target.value.replace(/[^\d.]/g, ""))}
                data-testid="pay-amount" />
              <Button variant="outline" onClick={() => setAmount(String(Number(due.balance)))}>
                {t("full")}
              </Button>
            </div>
            <div className="flex flex-wrap gap-2">
              {MODES.map((m) => (
                <Chip key={m} active={mode === m} onClick={() => setMode(m)}>{t(`mode.${m}`)}</Chip>
              ))}
            </div>
            <div className="grid grid-cols-2 gap-2">
              <Input placeholder={t("reference")} value={ref} onChange={(e) => setRef(e.target.value)} />
              <Input type="date" value={receivedOn} max={todayIst()}
                onChange={(e) => setReceivedOn(e.target.value)} aria-label={t("receivedOn")} />
            </div>
            <p className="text-xs text-muted">{t("noPaymentsNote")}</p>
            <Button className="w-full" size="lg" disabled={!(Number(amount) > 0) || busy}
              data-testid="pay-submit"
              onClick={() =>
                post("payments", { amount, mode, reference: ref || null, received_on: receivedOn },
                  () => { setPaying(false); setAmount(""); setRef(""); })
              }>
              {t("savePayment")}
            </Button>
          </div>
        </Sheet>
      )}
      {writingOff && (
        <Sheet open onOpenChange={(o) => !o && setWritingOff(false)} title={t("writeOff")}>
          <div className="space-y-3">
            <p className="text-sm text-muted">{t("writeOffWarn", { amount: fmtInr(due.balance) })}</p>
            <Input placeholder={t("writeOffReason")} value={reason} autoFocus
              onChange={(e) => setReason(e.target.value)} />
            <Button variant="danger" className="w-full" disabled={reason.trim().length < 3 || busy}
              onClick={() => post("write-off", { reason }, () => setWritingOff(false))}>
              {t("confirmWriteOff")}
            </Button>
          </div>
        </Sheet>
      )}
    </div>
  );
}
