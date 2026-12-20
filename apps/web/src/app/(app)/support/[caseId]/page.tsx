"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useTranslations } from "next-intl";
import { ArrowLeft, Hand, RefreshCw, Send, UserCheck, Wrench } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ErrorState, LoadingSkeleton } from "@/components/ui/screen-state";
import { ApiError, apiJson } from "@/lib/api";
import { authStore, decodePrincipal } from "@/lib/auth";
import { fmtDateTime, fmtPhone } from "@/lib/dates";
import { newClientKey } from "@/lib/inbox";
import {
  supportLabel,
  type SupportCaseDetail,
  type SupportEvent,
  type SupportStatus,
} from "@/lib/support";
import type { StaffMember } from "@/lib/types";
import { cn } from "@/lib/utils";

const SUPPORT_ROLES = ["owner", "sales", "service"];

const NEXT_STATUSES: Record<SupportStatus, { status: SupportStatus; key: string }[]> = {
  open: [
    { status: "in_progress", key: "markInProgress" },
    { status: "waiting_customer", key: "markWaiting" },
    { status: "resolved", key: "markResolved" },
    { status: "closed", key: "markClosed" },
  ],
  in_progress: [
    { status: "waiting_customer", key: "markWaiting" },
    { status: "resolved", key: "markResolved" },
    { status: "closed", key: "markClosed" },
  ],
  waiting_customer: [
    { status: "in_progress", key: "markInProgress" },
    { status: "resolved", key: "markResolved" },
    { status: "closed", key: "markClosed" },
  ],
  resolved: [
    { status: "closed", key: "markClosed" },
    { status: "open", key: "reopen" },
  ],
  closed: [{ status: "open", key: "reopen" }],
};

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

function EventItem({ event }: { event: SupportEvent }) {
  const t = useTranslations("support");
  const mine = event.actor_type === "staff";
  const payload = event.payload ?? {};
  const transition =
    (event.type === "status_changed" || event.type === "resolved" || event.type === "reopened") &&
    typeof payload.from === "string" &&
    typeof payload.to === "string"
      ? `${supportLabel(t, "status", payload.from)} → ${supportLabel(t, "status", payload.to)}`
      : null;
  return (
    <li className={cn("flex", mine ? "justify-end" : "justify-start")} data-testid="support-event">
      <div
        className={cn(
          "max-w-[90%] rounded-xl border px-3 py-2 text-sm",
          mine
            ? "border-primary/30 bg-primary/10"
            : event.actor_type === "system"
              ? "border-border bg-subtle text-muted"
              : "border-border bg-surface",
        )}
      >
        <p className="text-[11px] font-medium text-muted">
          {supportLabel(t, "events", event.type)} · {fmtDateTime(event.created_at)}
        </p>
        {event.body && <p className="mt-0.5 whitespace-pre-wrap break-words">{event.body}</p>}
        {!event.body && transition && <p className="mt-0.5">{transition}</p>}
      </div>
    </li>
  );
}

export default function SupportCasePage() {
  const { caseId } = useParams<{ caseId: string }>();
  const t = useTranslations("support");
  const [detail, setDetail] = useState<SupportCaseDetail | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [body, setBody] = useState("");
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const keyRef = useRef<string | null>(null);
  const principal = decodePrincipal(authStore.access);
  const isOwner = principal?.role === "owner";
  const [staff, setStaff] = useState<StaffMember[]>([]);
  const [showAssign, setShowAssign] = useState(false);

  const load = useCallback(async () => {
    setLoadError(null);
    try {
      setDetail(await apiJson.get<SupportCaseDetail>(`/v1/support/cases/${caseId}`));
    } catch (e) {
      setLoadError(e instanceof ApiError && e.status === 404 ? t("notFound") : t("loadFailed"));
    }
  }, [caseId, t]);

  useEffect(() => {
    load();
    const id = window.setInterval(load, 30_000);
    return () => window.clearInterval(id);
  }, [load]);

  useEffect(() => {
    if (!isOwner) return;
    apiJson.get<StaffMember[]>("/v1/users").then(setStaff).catch(() => {});
  }, [isOwner]);

  async function runAction(path: string, payload: unknown) {
    setBusy(true);
    setActionError(null);
    try {
      const updated = await apiJson.post<SupportCaseDetail>(path, payload);
      setDetail(updated);
      setShowAssign(false);
    } catch {
      setActionError(t("actionFailed"));
    } finally {
      setBusy(false);
    }
  }

  async function sendReply() {
    const text = body.trim();
    if (!text || busy) return;
    keyRef.current ??= newClientKey();
    setBusy(true);
    setActionError(null);
    try {
      await apiJson.post<SupportEvent>(`/v1/support/cases/${caseId}/reply`, {
        body: text,
        client_key: keyRef.current,
      });
      keyRef.current = null;
      setBody("");
      await load();
    } catch (e) {
      if (e instanceof ApiError) keyRef.current = null;
      setActionError(t("replyFailed"));
    } finally {
      setBusy(false);
    }
  }

  if (loadError) return <ErrorState message={loadError} onRetry={load} />;
  if (!detail) return <LoadingSkeleton />;

  const mine = principal?.user_id === detail.assigned_user_id;
  const transitions = NEXT_STATUSES[detail.status] ?? [];
  const assignable = staff.filter((u) => u.active && SUPPORT_ROLES.includes(u.role));

  return (
    <div className="space-y-4 pb-4">
      <Link
        href="/support"
        className="inline-flex items-center gap-1 text-sm text-muted hover:text-text"
        data-testid="support-back"
      >
        <ArrowLeft className="h-4 w-4" /> {t("allCases")}
      </Link>

      <Card className="space-y-3" data-testid="support-case-header">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <p className="text-xs text-muted">{t("caseDetail", { no: detail.case_no })}</p>
            <h1 className="break-words text-xl font-semibold">{detail.subject}</h1>
          </div>
          <Button
            aria-label={t("refresh")}
            disabled={busy}
            onClick={load}
            size="sm"
            type="button"
            variant="outline"
          >
            <RefreshCw className="h-4 w-4" />
          </Button>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <Badge tone={statusTone(detail.status)} data-testid="support-status-badge">
            {supportLabel(t, "status", detail.status)}
          </Badge>
          <Badge tone={priorityTone(detail.priority)}>
            {supportLabel(t, "priority", detail.priority)}
          </Badge>
          <Badge>{supportLabel(t, "categoryLabel", detail.category)}</Badge>
          {detail.needs_human && <Badge tone="hot">{t("needsHuman")}</Badge>}
        </div>

        <dl className="grid grid-cols-1 gap-1 text-sm sm:grid-cols-2">
          <div>
            <dt className="text-xs text-muted">{t("customer")}</dt>
            <dd className="break-words font-medium">{detail.customer_name}</dd>
          </div>
          <div>
            <dt className="text-xs text-muted">{t("phone")}</dt>
            <dd>
              <a className="text-primary underline" href={`tel:${detail.customer_phone}`}>
                {fmtPhone(detail.customer_phone)}
              </a>
            </dd>
          </div>
          <div>
            <dt className="text-xs text-muted">{t("language")}</dt>
            <dd className="uppercase">{detail.customer_language}</dd>
          </div>
          <div>
            <dt className="text-xs text-muted">{t("statusLabel")}</dt>
            <dd>{supportLabel(t, "status", detail.status)}</dd>
          </div>
        </dl>

        {detail.service_job && (
          <div className="rounded-xl border border-border p-3 text-sm" data-testid="support-linked-job">
            <p className="flex items-center gap-1.5 font-medium">
              <Wrench className="h-4 w-4" /> {t("serviceJob")}: {t("jobNo", { no: detail.service_job.job_no })}
            </p>
            <p className="mt-1 text-muted">
              {detail.service_job.tractor_model} ·{" "}
              {supportLabel(t, "jobStatus", detail.service_job.status)}
            </p>
            <p className="mt-1 break-words">{detail.service_job.complaint}</p>
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-subtle p-2">
          <p className="flex items-center gap-1.5 text-sm text-muted">
            <UserCheck className="h-4 w-4" />
            {detail.assigned_name ? t("assignedTo", { name: detail.assigned_name }) : t("unassigned")}
          </p>
          <div className="flex flex-wrap items-center gap-2">
            {!mine && (
              <Button
                data-testid="support-take-over"
                disabled={busy}
                onClick={() => runAction(`/v1/support/cases/${caseId}/take-over`, {})}
                size="sm"
                type="button"
              >
                <Hand className="h-4 w-4" /> {t("takeOver")}
              </Button>
            )}
            {isOwner && (
              <div className="relative">
                <Button
                  data-testid="support-assign-btn"
                  disabled={busy}
                  onClick={() => setShowAssign((o) => !o)}
                  size="sm"
                  type="button"
                  variant="outline"
                >
                  {t("assign")}
                </Button>
                {showAssign && (
                  <div
                    className="absolute right-0 top-full z-40 mt-1 w-48 rounded-xl border border-border bg-surface p-1 shadow-lg"
                    data-testid="support-assign-dropdown"
                  >
                    {assignable.map((u) => (
                      <button
                        key={u.id}
                        className="w-full rounded-lg px-3 py-1.5 text-left text-sm hover:bg-subtle"
                        data-testid={`support-assign-${u.id}`}
                        disabled={busy}
                        onClick={() => runAction(`/v1/support/cases/${caseId}/assign`, { user_id: u.id })}
                        type="button"
                      >
                        {u.name}
                        <span className="ml-1 text-xs text-muted">({u.role})</span>
                      </button>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        </div>

        <div className="flex flex-wrap gap-2" data-testid="support-status-actions">
          {transitions.map(({ status, key }) => (
            <Button
              key={status}
              data-testid={`support-status-${status}`}
              disabled={busy}
              onClick={() => runAction(`/v1/support/cases/${caseId}/status`, { status })}
              size="sm"
              type="button"
              variant={status === "resolved" ? "primary" : "outline"}
            >
              {t(key)}
            </Button>
          ))}
        </div>
      </Card>

      <Card className="space-y-3">
        <h2 className="font-semibold">{t("timeline")}</h2>
        <ol className="space-y-2" data-testid="support-timeline">
          {detail.events.map((e) => (
            <EventItem key={e.id} event={e} />
          ))}
        </ol>
      </Card>

      <Card className="space-y-2">
        <label className="block space-y-1">
          <span className="text-sm text-muted">{t("reply")}</span>
          <textarea
            className="min-h-24 w-full resize-y rounded-xl border border-border bg-surface px-3 py-2 text-sm text-text outline-none placeholder:text-muted focus:border-primary"
            data-testid="support-reply-box"
            maxLength={2000}
            onChange={(e) => setBody(e.target.value)}
            placeholder={t("replyPlaceholder")}
            rows={3}
            value={body}
          />
        </label>
        {actionError && (
          <p className="text-sm text-danger" role="alert">
            {actionError}
          </p>
        )}
        <Button
          className="w-full sm:w-auto"
          data-testid="support-reply-send"
          disabled={busy || !body.trim()}
          onClick={sendReply}
          type="button"
        >
          <Send className="h-4 w-4" /> {t(busy ? "replying" : "reply")}
        </Button>
      </Card>
    </div>
  );
}
