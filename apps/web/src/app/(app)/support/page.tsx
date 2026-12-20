"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import { Clock, Hand, LifeBuoy, UserCheck } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { Chip } from "@/components/ui/chip";
import { Empty } from "@/components/ui/empty";
import { ErrorState, LoadingSkeleton } from "@/components/ui/screen-state";
import { ApiError, apiJson } from "@/lib/api";
import { fmtDateTime } from "@/lib/dates";
import { supportLabel, type SupportCaseSummary, type SupportSummary } from "@/lib/support";

type View = "open" | "unassigned" | "mine" | "all";
const VIEWS: View[] = ["open", "unassigned", "mine", "all"];

const statusTone = (status: string) =>
  status === "in_progress"
    ? "primary"
    : status === "open"
      ? "warm"
      : status === "waiting_customer"
        ? "default"
        : "dead";

const priorityTone = (priority: string) =>
  priority === "urgent" ? "danger" : priority === "high" ? "hot" : priority === "low" ? "dead" : "default";

function CaseRow({ item }: { item: SupportCaseSummary }) {
  const t = useTranslations("support");
  return (
    <Link href={`/support/${item.id}`} data-testid="support-case-row">
      <Card className="space-y-1.5 p-3 hover:border-primary">
        <div className="flex items-start justify-between gap-2">
          <p className="min-w-0 break-words font-medium">
            {t("caseNo", { no: item.case_no })} · {item.subject}
          </p>
          <span className="shrink-0 text-xs text-muted">
            {fmtDateTime(item.last_event_at ?? item.created_at)}
          </span>
        </div>
        <p className="text-sm text-muted">{item.customer_name}</p>
        <div className="flex flex-wrap items-center gap-1.5">
          <Badge tone={statusTone(item.status)}>{supportLabel(t, "status", item.status)}</Badge>
          <Badge tone={priorityTone(item.priority)}>{supportLabel(t, "priority", item.priority)}</Badge>
          <Badge>{supportLabel(t, "categoryLabel", item.category)}</Badge>
          {item.needs_human && (
            <Badge tone="hot">
              <Hand className="mr-1 inline h-3 w-3" />
              {t("needsHuman")}
            </Badge>
          )}
          {item.assigned_name ? (
            <Badge tone="primary">
              <UserCheck className="mr-1 inline h-3 w-3" />
              {t("assignedTo", { name: item.assigned_name })}
            </Badge>
          ) : (
            <Badge tone="dead">
              <Clock className="mr-1 inline h-3 w-3" />
              {t("unassigned")}
            </Badge>
          )}
        </div>
      </Card>
    </Link>
  );
}

export default function SupportInboxPage() {
  const t = useTranslations("support");
  const [view, setView] = useState<View>("open");
  const [rows, setRows] = useState<SupportCaseSummary[] | null>(null);
  const [summary, setSummary] = useState<SupportSummary | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const [cases, stats] = await Promise.all([
        apiJson.get<SupportCaseSummary[]>(`/v1/support/cases?view=${view}`),
        apiJson.get<SupportSummary>("/v1/support/summary"),
      ]);
      setRows(cases);
      setSummary(stats);
    } catch (e) {
      setError(e instanceof ApiError && e.status === 403 ? t("noAccess") : t("loadFailed"));
    }
  }, [view, t]);

  useEffect(() => {
    setRows(null);
    load();
    const id = window.setInterval(load, 45_000);
    return () => window.clearInterval(id);
  }, [load]);

  if (error) return <ErrorState message={error} onRetry={load} />;

  const stats: { key: keyof SupportSummary; label: string }[] = [
    { key: "open", label: t("summaryOpen") },
    { key: "unassigned", label: t("summaryUnassigned") },
    { key: "urgent", label: t("summaryUrgent") },
    { key: "needs_human", label: t("summaryNeedsHuman") },
  ];

  return (
    <div className="space-y-4 pb-4">
      <header>
        <h1 className="flex items-center gap-2 text-xl font-semibold">
          <LifeBuoy className="h-5 w-5" /> {t("inboxTitle")}
        </h1>
        <p className="text-sm text-muted">{t("inboxSubtitle")}</p>
      </header>

      {summary && (
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-4" data-testid="support-summary">
          {stats.map(({ key, label }) => (
            <Card key={key} className="p-3">
              <p className="text-xl font-semibold">{summary[key]}</p>
              <p className="text-xs text-muted">{label}</p>
            </Card>
          ))}
        </div>
      )}

      <div className="flex flex-wrap gap-2">
        {VIEWS.map((v) => (
          <Chip
            key={v}
            active={view === v}
            onClick={() => setView(v)}
            testId={`support-view-${v}`}
          >
            {t(`views.${v}`)}
          </Chip>
        ))}
      </div>

      {rows === null && <LoadingSkeleton />}
      {rows && rows.length === 0 && (
        <Empty title={t("emptyCases")} body={t("emptyCasesBody")} />
      )}
      {rows && rows.length > 0 && (
        <div className="space-y-2">
          {rows.map((item) => (
            <CaseRow key={item.id} item={item} />
          ))}
        </div>
      )}
    </div>
  );
}
