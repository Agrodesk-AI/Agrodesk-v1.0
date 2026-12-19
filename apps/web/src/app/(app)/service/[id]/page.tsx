"use client";

import { ErrorState, LoadingSkeleton } from "@/components/ui/screen-state";
import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useTranslations } from "next-intl";
import { ArrowLeft, MessageCircle, Phone, Printer } from "lucide-react";
import { apiJson } from "@/lib/api";
import { authStore, decodePrincipal } from "@/lib/auth";
import { errText } from "@/lib/errors";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Chip } from "@/components/ui/chip";
import { Input } from "@/components/ui/input";
import { JobLines } from "@/components/job-lines";
import { Sheet } from "@/components/ui/sheet";
import { fmtDateTime, fmtPhone } from "@/lib/dates";
import { addDaysIso, fmtDay, fmtInr, todayIst } from "@/lib/money";
import type { JobStatus, ServiceJob } from "@/lib/types";

const NEXT: Record<JobStatus, JobStatus[]> = {
  open: ["in_progress"],
  in_progress: ["ready"],
  ready: ["delivered", "in_progress"],
  delivered: [],
  cancelled: [],
};
const NEXT_SERVICE_PRESETS = [30, 90, 180];

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex justify-between gap-3 py-1 text-sm">
      <span className="text-muted">{label}</span>
      <span className="text-right">{children}</span>
    </div>
  );
}

function DeliverSheet({
  job,
  onDone,
  onCancel,
}: {
  job: ServiceJob;
  onDone(j: ServiceJob): void;
  onCancel(): void;
}) {
  const t = useTranslations("service");
  const jc = useTranslations("jobCard");
  const fromLines = !!job.totals;
  const [bill, setBill] = useState(
    job.totals ? String(Number(job.totals.total)) : job.estimate_amount ? String(Number(job.estimate_amount)) : "",
  );
  const [meter, setMeter] = useState(job.hour_meter != null ? String(job.hour_meter) : "");
  const [byHours, setByHours] = useState(false);
  const [dueHours, setDueHours] = useState(job.hour_meter != null ? String(job.hour_meter + 250) : "");
  const [paid, setPaid] = useState<string | null>(null);
  const [nextDays, setNextDays] = useState<number | null>(job.job_type.endsWith("service") ? 90 : null);
  const [work, setWork] = useState(job.work_done ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const paidValue = paid ?? bill;
  const balance = Math.max(0, Number(bill || 0) - Number(paidValue || 0));

  async function submit() {
    setBusy(true);
    setError(null);
    try {
      onDone(
        await apiJson.post<ServiceJob>(`/v1/service/jobs/${job.id}/transition`, {
          to_status: "delivered",
          ...(fromLines ? {} : { final_amount: bill }),
          amount_paid: paidValue || "0",
          work_done: work || null,
          hour_meter: meter ? Number(meter) : null,
          next_service_due_on: !byHours && nextDays ? addDaysIso(todayIst(), nextDays) : null,
          next_service_due_hours: byHours && dueHours ? Number(dueHours) : null,
        }),
      );
    } catch (e) {
      setError(errText(t, e));
      setBusy(false);
    }
  }

  return (
    <Sheet open onOpenChange={(o) => !o && onCancel()} title={t("deliverTitle")}>
      <div className="space-y-3">
        <label className="block space-y-1">
          <span className="text-xs text-muted">{t("finalBill")}</span>
          <Input inputMode="decimal" value={bill} data-testid="deliver-bill" readOnly={fromLines}
            className={fromLines ? "bg-subtle" : undefined}
            onChange={(e) => setBill(e.target.value.replace(/[^\d.]/g, ""))} />
          {fromLines && <span className="text-xs text-muted">{jc("billFromLines")}</span>}
        </label>
        <label className="block space-y-1">
          <span className="text-xs text-muted">{t("paidNow")}</span>
          <Input inputMode="decimal" value={paidValue} data-testid="deliver-paid"
            onChange={(e) => setPaid(e.target.value.replace(/[^\d.]/g, ""))} />
        </label>
        {balance > 0 && (
          <p className="rounded-xl bg-secondary/15 p-2 text-sm" data-testid="deliver-balance">
            {t("balanceToDues", { amount: fmtInr(balance) })}
          </p>
        )}
        <label className="block space-y-1">
          <span className="text-xs text-muted">{jc("meterNow")}</span>
          <Input inputMode="numeric" value={meter} data-testid="deliver-meter"
            onChange={(e) => setMeter(e.target.value.replace(/\D/g, "").slice(0, 6))} />
        </label>
        <div className="space-y-1">
          <span className="text-xs text-muted">{t("nextService")}</span>
          <div className="flex flex-wrap gap-2">
            {NEXT_SERVICE_PRESETS.map((d) => (
              <Chip key={d} active={!byHours && nextDays === d} onClick={() => { setByHours(false); setNextDays(d); }}>
                {t("inDays", { n: d })}
              </Chip>
            ))}
            <Chip active={byHours} onClick={() => setByHours(true)} data-testid="by-hours">{jc("byHours")}</Chip>
            <Chip active={!byHours && nextDays === null} onClick={() => { setByHours(false); setNextDays(null); }}>
              {t("noReminder")}
            </Chip>
          </div>
          {byHours && (
            <div className="space-y-1">
              <Input inputMode="numeric" value={dueHours} placeholder="1500" data-testid="deliver-due-hours"
                onChange={(e) => setDueHours(e.target.value.replace(/\D/g, "").slice(0, 6))} />
              <span className="text-xs text-muted">{jc("byHoursHint")}</span>
            </div>
          )}
        </div>
        <textarea
          className="min-h-16 w-full rounded-xl border border-border bg-surface p-3 text-sm outline-none focus:border-primary"
          placeholder={t("workDone")}
          value={work}
          onChange={(e) => setWork(e.target.value)}
        />
        {error && <p className="text-sm text-danger">{error}</p>}
        <Button className="w-full" size="lg"
          disabled={!bill || busy || (byHours && !(Number(dueHours) > Number(meter || 0) && meter))} onClick={submit}
          data-testid="deliver-submit">
          {t("confirmDeliver")}
        </Button>
      </div>
    </Sheet>
  );
}

export default function JobDetail() {
  const t = useTranslations("service");
  const jcT = useTranslations("jobCard");
  const { id } = useParams<{ id: string }>();
  const [job, setJob] = useState<ServiceJob | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [delivering, setDelivering] = useState(false);
  const [cancelling, setCancelling] = useState(false);
  const [reason, setReason] = useState("");
  const [sharing, setSharing] = useState(false);
  const [shared, setShared] = useState(false);
  const canSeeDues = ["owner", "recovery"].includes(decodePrincipal(authStore.access)?.role ?? "");

  const load = useCallback(async () => {
    setError(null);
    try {
      setJob(await apiJson.get<ServiceJob>(`/v1/service/jobs/${id}`));
    } catch {
      setError(t("loadFailed"));
    }
  }, [id, t]);
  useEffect(() => {
    load();
  }, [load]);

  async function move(to: JobStatus, extra: Record<string, unknown> = {}) {
    setBusy(true);
    setError(null);
    try {
      setJob(await apiJson.post<ServiceJob>(`/v1/service/jobs/${id}/transition`, {
        to_status: to,
        ...extra,
      }));
    } catch (e) {
      setError(errText(t, e));
    } finally {
      setBusy(false);
    }
  }

  if (error && !job) return <ErrorState message={error} onRetry={load} />;
  if (!job) return <LoadingSkeleton />;
  const open = NEXT[job.status].length > 0;

  return (
    <div className="space-y-4 pb-4">
      <Link href="/service" className="inline-flex items-center gap-1 text-sm text-muted">
        <ArrowLeft className="h-4 w-4" /> {t("title")}
      </Link>
      <header className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs text-muted">#{job.job_no} · {t(`type.${job.job_type}`)}</p>
          <h1 className="text-xl font-semibold">{job.tractor_model}</h1>
          {job.registration_no && <p className="text-sm text-muted">{job.registration_no}</p>}
        </div>
        <Badge tone={job.status === "ready" ? "primary" : job.status === "cancelled" ? "dead" : "default"}
          data-testid="job-status">
          {t(`status.${job.status}`)}
        </Badge>
      </header>

      <Card className="space-y-2">
        <div className="flex items-center justify-between">
          <div>
            <p className="font-medium">{job.customer_name}</p>
            <p className="text-sm text-muted">{fmtPhone(job.customer_phone)}</p>
          </div>
          <a href={`tel:${job.customer_phone}`}>
            <Button variant="outline" size="sm"><Phone className="h-4 w-4" /> {t("call")}</Button>
          </a>
        </div>
        <p className="rounded-xl bg-subtle p-3 text-sm">{job.complaint}</p>
        {job.work_done && <p className="text-sm"><span className="text-muted">{t("workDone")}: </span>{job.work_done}</p>}
      </Card>

      <Card className="divide-y divide-border">
        <Row label={t("assigned")}>{job.assigned_name ?? "—"}</Row>
        <Row label={t("hourMeter")}>{job.hour_meter ?? "—"}</Row>
        <Row label={t("promisedLabel")}>{fmtDateTime(job.promised_at)}</Row>
        <Row label={t("estimate")}>{fmtInr(job.estimate_amount)}</Row>
        {job.final_amount && <Row label={t("finalBill")}>{fmtInr(job.final_amount)}</Row>}
        {job.amount_paid && <Row label={t("paidNow")}>{fmtInr(job.amount_paid)}</Row>}
        {job.delivered_at && <Row label={t("deliveredAt")}>{fmtDateTime(job.delivered_at)}</Row>}
        {job.next_service_due_on && (
          <Row label={t("nextService")}>
            {fmtDay(job.next_service_due_on)}
            {job.next_service_due_hours ? ` · ${job.next_service_due_hours} h` : ""}
          </Row>
        )}
        {job.cancelled_reason && <Row label={t("cancelReason")}>{job.cancelled_reason}</Row>}
        {job.due_id && (
          <Row label={t("balanceDue")}>
            {/* dues are owner + recovery only; the mechanic just sees what was left unpaid */}
            {canSeeDues ? (
              <Link href={`/dues/${job.due_id}`} className="text-primary underline">
                {t("openDue")}
              </Link>
            ) : (
              fmtInr(Number(job.final_amount) - Number(job.amount_paid))
            )}
          </Row>
        )}
      </Card>

      <JobLines job={job} editable={open} onChange={setJob} />
      <div className="flex flex-wrap items-center gap-4">
        <Link href={`/service/${job.id}/card`} data-testid="print-card"
          className="inline-flex items-center gap-1.5 text-sm text-primary hover:underline">
          <Printer className="h-4 w-4" /> {jcT("printCard")}
        </Link>
        {job.status !== "cancelled" && (
          <button
            className="inline-flex items-center gap-1.5 text-sm text-primary hover:underline disabled:opacity-50"
            disabled={sharing || shared}
            data-testid="share-whatsapp"
            onClick={async () => {
              setSharing(true);
              setError(null);
              try {
                await apiJson.post(`/v1/service/jobs/${job.id}/share`, {
                  client_key: `wa-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`,
                });
                setShared(true);
              } catch (e) {
                setError(errText(t, e));
              } finally {
                setSharing(false);
              }
            }}
          >
            <MessageCircle className="h-4 w-4" />
            {shared ? jcT("shared") : jcT("shareWhatsApp")}
          </button>
        )}
      </div>

      {error && <p className="text-sm text-danger">{error}</p>}
      {open && (
        <div className="flex flex-wrap gap-2">
          {NEXT[job.status].map((to) =>
            to === "delivered" ? (
              <Button key={to} onClick={() => setDelivering(true)} disabled={busy}
                className="flex-1" data-testid="action-delivered">
                {t(`action.${to}`)}
              </Button>
            ) : (
              <Button key={to} variant={to === "in_progress" && job.status === "ready" ? "outline" : "primary"}
                onClick={() => move(to)} disabled={busy} className="flex-1"
                data-testid={`action-${to}`}>
                {t(job.status === "ready" ? "action.rework" : `action.${to}`)}
              </Button>
            ),
          )}
          <Button variant="ghost" onClick={() => setCancelling(true)} disabled={busy}>
            {t("action.cancelled")}
          </Button>
        </div>
      )}

      {delivering && (
        <DeliverSheet job={job} onCancel={() => setDelivering(false)}
          onDone={(j) => { setJob(j); setDelivering(false); }} />
      )}
      {cancelling && (
        <Sheet open onOpenChange={(o) => !o && setCancelling(false)} title={t("cancelTitle")}>
          <div className="space-y-3">
            <Input placeholder={t("cancelReason")} value={reason}
              onChange={(e) => setReason(e.target.value)} autoFocus />
            <Button variant="danger" className="w-full" disabled={reason.trim().length < 3 || busy}
              onClick={async () => { await move("cancelled", { cancelled_reason: reason }); setCancelling(false); }}>
              {t("confirmCancel")}
            </Button>
          </div>
        </Sheet>
      )}
    </div>
  );
}
