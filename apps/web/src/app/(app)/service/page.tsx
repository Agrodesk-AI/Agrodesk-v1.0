"use client";

import { WorkspaceTitle } from "@/components/workspace-title";

import { ErrorState, LoadingSkeleton } from "@/components/ui/screen-state";
import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { Plus } from "lucide-react";
import { apiJson, ApiError } from "@/lib/api";
import { errText } from "@/lib/errors";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Chip } from "@/components/ui/chip";
import { Empty } from "@/components/ui/empty";
import { Input } from "@/components/ui/input";
import { Sheet } from "@/components/ui/sheet";
import { fmtDateTime } from "@/lib/dates";
import { fmtInr } from "@/lib/money";
import { cn } from "@/lib/utils";
import type { JobStatus, JobType, ServiceJob } from "@/lib/types";

const COLUMNS: JobStatus[] = ["open", "in_progress", "ready"];
const JOB_TYPES: JobType[] = ["paid_service", "free_service", "repair", "warranty", "breakdown"];

function JobCard({ job }: { job: ServiceJob }) {
  const t = useTranslations("service");
  const late = job.promised_at && new Date(job.promised_at) < new Date() && job.status !== "ready";
  return (
    <Link href={`/service/${job.id}`} data-testid="job-card">
      <Card className="space-y-1 p-3 hover:border-primary">
        <div className="flex items-center justify-between gap-2">
          <span className="text-xs text-muted">#{job.job_no} · {t(`type.${job.job_type}`)}</span>
          {job.estimate_amount && (
            <span className="text-xs text-muted">{fmtInr(job.estimate_amount)}</span>
          )}
        </div>
        <p className="font-medium">{job.customer_name}</p>
        <p className="text-sm text-muted">
          {job.tractor_model}
          {job.registration_no && ` · ${job.registration_no}`}
        </p>
        <p className="line-clamp-2 text-sm">{job.complaint}</p>
        <div className="flex items-center justify-between pt-1 text-xs text-muted">
          <span>{job.assigned_name ?? "—"}</span>
          {job.promised_at && (
            <span className={cn(late && "font-medium text-danger")}>
              {t("promised", { time: fmtDateTime(job.promised_at) })}
            </span>
          )}
        </div>
      </Card>
    </Link>
  );
}

function NewJobSheet({ onClose }: { onClose(): void }) {
  const t = useTranslations("service");
  const router = useRouter();
  const [phone, setPhone] = useState("");
  const [name, setName] = useState("");
  const [model, setModel] = useState("");
  const [reg, setReg] = useState("");
  const [hours, setHours] = useState("");
  const [complaint, setComplaint] = useState("");
  const [estimate, setEstimate] = useState("");
  const [jobType, setJobType] = useState<JobType>("paid_service");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const ready =
    phone.replace(/\D/g, "").length >= 10 && name.trim() && model.trim() && complaint.trim();

  async function submit() {
    setBusy(true);
    setError(null);
    try {
      const job = await apiJson.post<ServiceJob>("/v1/service/jobs", {
        customer: { name, phone },
        job_type: jobType,
        tractor_model: model,
        registration_no: reg || null,
        hour_meter: hours ? Number(hours) : null,
        complaint,
        estimate_amount: estimate || null,
      });
      router.push(`/service/${job.id}`);
    } catch (e) {
      setError(errText(t, e));
      setBusy(false);
    }
  }

  return (
    <Sheet open onOpenChange={(o) => !o && onClose()} title={t("newJob")}>
      <div className="max-h-[70dvh] space-y-3 overflow-y-auto pb-1">
        <Input inputMode="numeric" placeholder={t("phone")} value={phone}
          onChange={(e) => setPhone(e.target.value)} autoFocus data-testid="job-phone" />
        <Input placeholder={t("customerName")} value={name}
          onChange={(e) => setName(e.target.value)} data-testid="job-name" />
        <Input placeholder={t("tractorModel")} value={model}
          onChange={(e) => setModel(e.target.value)} data-testid="job-model" />
        <div className="grid grid-cols-2 gap-2">
          <Input placeholder={t("regNo")} value={reg} onChange={(e) => setReg(e.target.value)} />
          <Input inputMode="numeric" placeholder={t("hourMeter")} value={hours}
            onChange={(e) => setHours(e.target.value.replace(/\D/g, ""))} />
        </div>
        <div className="flex flex-wrap gap-2">
          {JOB_TYPES.map((x) => (
            <Chip key={x} active={jobType === x} onClick={() => setJobType(x)}>
              {t(`type.${x}`)}
            </Chip>
          ))}
        </div>
        <textarea
          className="min-h-20 w-full rounded-xl border border-border bg-surface p-3 text-base outline-none focus:border-primary"
          placeholder={t("complaint")}
          value={complaint}
          onChange={(e) => setComplaint(e.target.value)}
          data-testid="job-complaint"
        />
        <Input inputMode="decimal" placeholder={t("estimate")} value={estimate}
          onChange={(e) => setEstimate(e.target.value.replace(/[^\d.]/g, ""))} />
        {error && <p className="text-sm text-danger">{error}</p>}
        <Button className="w-full" size="lg" disabled={!ready || busy} onClick={submit}
          data-testid="job-submit">
          {t("openJob")}
        </Button>
      </div>
    </Sheet>
  );
}

export default function ServiceBoard() {
  const t = useTranslations("service");
  const [view, setView] = useState<"active" | "delivered">("active");
  const [jobs, setJobs] = useState<ServiceJob[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);

  const load = useCallback(async () => {
    setError(null);
    try {
      setJobs(await apiJson.get<ServiceJob[]>(`/v1/service/jobs?view=${view}`));
    } catch (e) {
      setError(e instanceof ApiError && e.status === 403 ? t("noAccess") : t("loadFailed"));
    }
  }, [view, t]);

  useEffect(() => {
    setJobs(null);
    load();
  }, [load]);

  return (
    <div className="space-y-4 pb-4">
      <header className="flex flex-wrap items-center justify-between gap-3 rounded-3xl border border-border-button-default bg-background-primary-default p-4">
        <WorkspaceTitle assistant="naira">{t("title")}</WorkspaceTitle>
        <Button size="sm" onClick={() => setAdding(true)} data-testid="new-job">
          <Plus className="h-4 w-4" /> {t("newJob")}
        </Button>
      </header>
      <div className="flex gap-2">
        <Chip active={view === "active"} onClick={() => setView("active")}>{t("viewActive")}</Chip>
        <Chip active={view === "delivered"} onClick={() => setView("delivered")}>
          {t("viewDelivered")}
        </Chip>
      </div>

      {error && <ErrorState message={error} onRetry={load} />}
      {!error && jobs === null && <LoadingSkeleton />}
      {jobs && jobs.length === 0 && <Empty title={t("empty")} body={t("emptyBody")} />}

      {jobs && jobs.length > 0 && view === "active" && (
        <div className="grid gap-4 md:grid-cols-3">
          {COLUMNS.map((col) => {
            const items = jobs.filter((j) => j.status === col);
            return (
              <section key={col} className="space-y-2" data-testid={`col-${col}`}>
                <h2 className="text-sm font-medium text-muted">
                  {t(`status.${col}`)} · {items.length}
                </h2>
                {items.map((j) => <JobCard key={j.id} job={j} />)}
              </section>
            );
          })}
        </div>
      )}
      {jobs && jobs.length > 0 && view === "delivered" && (
        <div className="grid gap-2 md:grid-cols-2">
          {jobs.map((j) => <JobCard key={j.id} job={j} />)}
        </div>
      )}
      {adding && <NewJobSheet onClose={() => setAdding(false)} />}
    </div>
  );
}
