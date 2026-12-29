"use client";

import { WorkspaceTitle } from "@/components/workspace-title";

import { ErrorState, LoadingSkeleton } from "@/components/ui/screen-state";
import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { AlertTriangle, Download, Plus } from "lucide-react";
import { apiJson, apiRaw, ApiError } from "@/lib/api";
import { errText } from "@/lib/errors";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Chip } from "@/components/ui/chip";
import { Empty } from "@/components/ui/empty";
import { Input } from "@/components/ui/input";
import { Sheet } from "@/components/ui/sheet";
import { bucketTone, fmtDay, fmtInr, todayIst } from "@/lib/money";
import { cn } from "@/lib/utils";
import type { Due, DueBucket, DueDetail, DueKind, DuesSummary } from "@/lib/types";

const KINDS: DueKind[] = ["tractor_balance", "service_bill", "parts", "implement", "other"];
type Filter = "all" | Exclude<DueBucket, "closed">;

function Stat({ label, value, danger }: { label: string; value: string; danger?: boolean }) {
  return (
    <Card className="space-y-1 p-3">
      <p className="text-xs text-muted">{label}</p>
      <p className="flex items-center gap-1 text-lg font-semibold tabular-nums">
        {danger && <AlertTriangle className="h-4 w-4 text-danger" aria-hidden />}
        {value}
      </p>
    </Card>
  );
}

function NewDueSheet({ onClose }: { onClose(): void }) {
  const t = useTranslations("dues");
  const router = useRouter();
  const [phone, setPhone] = useState("");
  const [name, setName] = useState("");
  const [kind, setKind] = useState<DueKind>("tractor_balance");
  const [amount, setAmount] = useState("");
  const [dueOn, setDueOn] = useState(todayIst());
  const [desc, setDesc] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const ready = phone.replace(/\D/g, "").length >= 10 && name.trim() && Number(amount) > 0 && dueOn;

  async function submit() {
    setBusy(true);
    setError(null);
    try {
      const due = await apiJson.post<DueDetail>("/v1/dues", {
        customer: { name, phone },
        kind,
        amount,
        due_on: dueOn,
        description: desc || null,
      });
      router.push(`/dues/${due.id}`);
    } catch (e) {
      setError(errText(t, e));
      setBusy(false);
    }
  }

  return (
    <Sheet open onOpenChange={(o) => !o && onClose()} title={t("newDue")}>
      <div className="max-h-[70dvh] space-y-3 overflow-y-auto pb-1">
        <Input inputMode="numeric" placeholder={t("phone")} value={phone} autoFocus
          onChange={(e) => setPhone(e.target.value)} data-testid="due-phone" />
        <Input placeholder={t("customerName")} value={name}
          onChange={(e) => setName(e.target.value)} data-testid="due-name" />
        <div className="flex flex-wrap gap-2">
          {KINDS.map((k) => (
            <Chip key={k} active={kind === k} onClick={() => setKind(k)}>{t(`kind.${k}`)}</Chip>
          ))}
        </div>
        <div className="grid grid-cols-2 gap-2">
          <Input inputMode="decimal" placeholder={t("amount")} value={amount}
            onChange={(e) => setAmount(e.target.value.replace(/[^\d.]/g, ""))}
            data-testid="due-amount" />
          <Input type="date" value={dueOn} onChange={(e) => setDueOn(e.target.value)}
            aria-label={t("dueOn")} />
        </div>
        <Input placeholder={t("description")} value={desc} onChange={(e) => setDesc(e.target.value)} />
        <p className="text-xs text-muted">{t("noPaymentsNote")}</p>
        {error && <p className="text-sm text-danger">{error}</p>}
        <Button className="w-full" size="lg" disabled={!ready || busy} onClick={submit}
          data-testid="due-submit">
          {t("addDue")}
        </Button>
      </div>
    </Sheet>
  );
}

export default function DuesPage() {
  const t = useTranslations("dues");
  const [summary, setSummary] = useState<DuesSummary | null>(null);
  const [dues, setDues] = useState<Due[] | null>(null);
  const [filter, setFilter] = useState<Filter>("all");
  const [mine, setMine] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);

  const load = useCallback(async () => {
    setError(null);
    const qs = new URLSearchParams({ status: "open" });
    if (filter !== "all") qs.set("bucket", filter);
    if (mine) qs.set("mine", "true");
    try {
      const [s, d] = await Promise.all([
        apiJson.get<DuesSummary>("/v1/dues/summary"),
        apiJson.get<Due[]>(`/v1/dues?${qs}`),
      ]);
      setSummary(s);
      setDues(d);
    } catch (e) {
      setError(e instanceof ApiError && e.status === 403 ? t("noAccess") : t("loadFailed"));
    }
  }, [filter, mine, t]);

  useEffect(() => {
    load();
  }, [load]);

  if (error) return <ErrorState message={error} onRetry={load} />;
  if (!summary || !dues) return <LoadingSkeleton />;

  return (
    <div className="space-y-4 pb-4">
      <header className="flex flex-wrap items-center justify-between gap-3 rounded-3xl border border-border-button-default bg-background-primary-default p-4">
        <WorkspaceTitle assistant="mira">{t("title")}</WorkspaceTitle>
        <div className="flex gap-2">
          <Button size="sm" variant="ghost" onClick={async () => {
            const res = await apiRaw("/v1/dues/report.pdf");
            if (!res.ok) return;
            const blob = await res.blob();
            const url = URL.createObjectURL(blob);
            const a = document.createElement("a");
            a.href = url;
            a.download = `dues-report.pdf`;
            a.click();
            URL.revokeObjectURL(url);
          }} title={t("downloadReport")}>
            <Download className="h-4 w-4" />
          </Button>
          <Button size="sm" onClick={() => setAdding(true)} data-testid="new-due">
            <Plus className="h-4 w-4" /> {t("newDue")}
          </Button>
        </div>
      </header>

      <div className="grid grid-cols-2 gap-3 md:grid-cols-4" data-testid="dues-summary">
        <Stat label={t("outstanding", { n: summary.open_count })} value={fmtInr(summary.outstanding)} />
        <Stat label={t("overdue")} value={fmtInr(summary.overdue)} danger={Number(summary.overdue) > 0} />
        <Stat label={t("promisedWeek")} value={fmtInr(summary.promised_this_week)} />
        <Stat label={t("collectedMonth")} value={fmtInr(summary.collected_this_month)} />
      </div>

      <div className="flex flex-wrap items-center gap-2" role="group" aria-label={t("ageing")}>
        <Chip active={filter === "all"} onClick={() => setFilter("all")}>{t("all")}</Chip>
        {summary.buckets.map((b) => (
          <Chip key={b.bucket} active={filter === b.bucket} onClick={() => setFilter(b.bucket)}
            testId={`bucket-${b.bucket}`}>
            {t(`bucket.${b.bucket}`)} · {b.count} · {fmtInr(b.balance)}
          </Chip>
        ))}
        <label className="ml-auto flex items-center gap-2 text-xs text-muted">
          <input type="checkbox" checked={mine} onChange={(e) => setMine(e.target.checked)}
            className="h-4 w-4 accent-primary" />
          {t("mine")}
        </label>
      </div>

      {dues.length === 0 ? (
        <Empty title={t("empty")} body={t("emptyBody")} />
      ) : (
        <ul className="space-y-2">
          {dues.map((d) => (
            <li key={d.id}>
              <Link href={`/dues/${d.id}`} data-testid="due-row">
                <Card className="flex items-center justify-between gap-3 p-3 hover:border-primary">
                  <div className="min-w-0">
                    <p className="truncate font-medium">{d.customer_name}</p>
                    <p className="truncate text-xs text-muted">
                      {t(`kind.${d.kind}`)}{d.description && ` · ${d.description}`}
                    </p>
                    <p className="mt-1 flex flex-wrap items-center gap-1 text-xs">
                      <Badge tone={bucketTone(d.bucket)}>
                        {d.days_overdue > 0
                          ? t("daysOverdue", { n: d.days_overdue })
                          : t("dueOnDay", { day: fmtDay(d.due_on) })}
                      </Badge>
                      {d.promised_on && <Badge tone="primary">{t("promisedOn", { day: fmtDay(d.promised_on) })}</Badge>}
                      {d.disputed && <Badge tone="danger">{t("disputed")}</Badge>}
                    </p>
                  </div>
                  <div className="shrink-0 text-right">
                    <p className={cn("font-semibold tabular-nums")}>{fmtInr(d.balance)}</p>
                    {d.balance !== d.amount && (
                      <p className="text-xs text-muted">{t("ofAmount", { amount: fmtInr(d.amount) })}</p>
                    )}
                    <p className="text-xs text-muted">{d.assigned_name ?? "—"}</p>
                  </div>
                </Card>
              </Link>
            </li>
          ))}
        </ul>
      )}
      {adding && <NewDueSheet onClose={() => setAdding(false)} />}
    </div>
  );
}
