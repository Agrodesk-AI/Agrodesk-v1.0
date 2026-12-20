"use client";

import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { useLocale, useTranslations } from "next-intl";
import { ArrowLeft, LifeBuoy, MessageSquare, RefreshCw, Send, Wrench } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Chip } from "@/components/ui/chip";
import { Empty } from "@/components/ui/empty";
import { ErrorState, LoadingSkeleton } from "@/components/ui/screen-state";
import { ApiError, apiJson } from "@/lib/api";
import { fmtDateTime } from "@/lib/dates";
import { newClientKey } from "@/lib/inbox";
import {
  supportLabel,
  type PartAvailability,
  type ServiceJobStatus,
  type SupportCase,
  type SupportCaseAck,
  type SupportCategory,
  type SupportDealer,
  type SupportEvent,
} from "@/lib/support";
import { cn } from "@/lib/utils";

const CATEGORIES: SupportCategory[] = [
  "complaint",
  "service_request",
  "parts_inquiry",
  "callback",
  "general",
];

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

function EventRow({ event }: { event: SupportEvent }) {
  const t = useTranslations("support");
  const mine = event.actor_type === "customer";
  return (
    <li className={cn("flex", mine ? "justify-end" : "justify-start")}>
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
      </div>
    </li>
  );
}

export default function FarmerSupportPage() {
  const t = useTranslations("support");
  const locale = useLocale();
  const language = locale === "hi" || locale === "mr" ? locale : "en";

  const [dealers, setDealers] = useState<SupportDealer[] | null>(null);
  const [dealersError, setDealersError] = useState<string | null>(null);
  const [dealerId, setDealerId] = useState<string | null>(null);

  const [cases, setCases] = useState<SupportCase[] | null>(null);
  const [casesError, setCasesError] = useState<string | null>(null);
  const [openCase, setOpenCase] = useState<SupportCase | null>(null);
  const [openError, setOpenError] = useState<string | null>(null);

  const [jobs, setJobs] = useState<ServiceJobStatus[] | null>(null);
  const [parts, setParts] = useState<PartAvailability[] | null>(null);
  const [partsError, setPartsError] = useState<string | null>(null);
  const [partQuery, setPartQuery] = useState("");
  const [searchingParts, setSearchingParts] = useState(false);

  const [category, setCategory] = useState<"" | SupportCategory>("");
  const [subject, setSubject] = useState("");
  const [description, setDescription] = useState("");
  const [jobId, setJobId] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [ack, setAck] = useState<SupportCaseAck | null>(null);
  const createKeyRef = useRef<string | null>(null);

  const [message, setMessage] = useState("");
  const [sending, setSending] = useState(false);
  const [messageError, setMessageError] = useState<string | null>(null);

  const selected = dealers?.find((d) => d.dealer_id === dealerId) ?? dealers?.[0] ?? null;

  const loadDealers = useCallback(async () => {
    setDealersError(null);
    try {
      const list = await apiJson.get<SupportDealer[]>("/v1/farmer/support/dealers");
      setDealers(list);
      setDealerId((current) => current ?? list[0]?.dealer_id ?? null);
    } catch (e) {
      setDealersError(e instanceof ApiError && e.status === 403 ? t("noAccess") : t("loadFailed"));
    }
  }, [t]);

  useEffect(() => {
    loadDealers();
  }, [loadDealers]);

  const loadCases = useCallback(
    async (customerId: string) => {
      setCasesError(null);
      try {
        setCases(
          await apiJson.get<SupportCase[]>(
            `/v1/farmer/support/cases?customer_id=${encodeURIComponent(customerId)}`,
          ),
        );
      } catch (e) {
        setCasesError(e instanceof ApiError && e.status === 403 ? t("noAccess") : t("loadFailed"));
      }
    },
    [t],
  );

  const loadParts = useCallback(
    async (customerId: string, q: string) => {
      setPartsError(null);
      setSearchingParts(true);
      try {
        const params = new URLSearchParams({ customer_id: customerId });
        if (q.trim()) params.set("q", q.trim());
        setParts(await apiJson.get<PartAvailability[]>(`/v1/farmer/support/parts?${params}`));
      } catch {
        setPartsError(t("loadFailed"));
      } finally {
        setSearchingParts(false);
      }
    },
    [t],
  );

  useEffect(() => {
    if (!selected) return;
    const customerId = selected.customer_id;
    setOpenCase(null);
    setOpenError(null);
    setMessageError(null);
    setParts(null);
    setPartsError(null);
    setJobs(null);
    loadCases(customerId);
    apiJson
      .get<ServiceJobStatus[]>(`/v1/farmer/support/service-jobs?customer_id=${encodeURIComponent(customerId)}`)
      .then(setJobs)
      .catch(() => setJobs([]));
    loadParts(customerId, "");
  }, [selected, loadCases, loadParts]);

  async function openDetail(caseId: string) {
    setOpenError(null);
    try {
      setOpenCase(await apiJson.get<SupportCase>(`/v1/farmer/support/cases/${caseId}`));
    } catch {
      setOpenError(t("loadFailed"));
    }
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selected || submitting) return;
    const cleanSubject = subject.trim();
    const cleanDescription = description.trim();
    if (!cleanSubject || !cleanDescription) return;
    createKeyRef.current ??= newClientKey();
    setSubmitting(true);
    setSubmitError(null);
    try {
      const response = await apiJson.post<SupportCaseAck>("/v1/farmer/support/cases", {
        customer_id: selected.customer_id,
        category: category || undefined,
        subject: cleanSubject,
        description: cleanDescription,
        service_job_id: jobId || undefined,
        language,
        client_key: createKeyRef.current,
      });
      createKeyRef.current = null;
      setAck(response);
      setSubject("");
      setDescription("");
      setCategory("");
      setJobId("");
      await loadCases(selected.customer_id);
      await openDetail(response.case_id);
    } catch (e) {
      if (e instanceof ApiError) createKeyRef.current = null;
      setSubmitError(t("submitFailed"));
    } finally {
      setSubmitting(false);
    }
  }

  async function sendMessage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!openCase || sending || !message.trim()) return;
    setSending(true);
    setMessageError(null);
    try {
      await apiJson.post<SupportEvent>(`/v1/farmer/support/cases/${openCase.id}/messages`, {
        body: message.trim(),
      });
      setMessage("");
      await openDetail(openCase.id);
      if (selected) await loadCases(selected.customer_id);
    } catch {
      setMessageError(t("messageFailed"));
    } finally {
      setSending(false);
    }
  }

  function searchParts(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (selected) loadParts(selected.customer_id, partQuery);
  }

  if (dealersError) return <ErrorState message={dealersError} onRetry={loadDealers} />;
  if (!dealers) return <LoadingSkeleton />;

  if (dealers.length === 0) {
    return (
      <section className="space-y-3">
        <header>
          <h1 className="text-xl font-semibold text-text">{t("title")}</h1>
          <p className="mt-1 text-sm text-muted">{t("subtitle")}</p>
        </header>
        <Empty title={t("noDealers")} body={t("noDealersBody")} />
      </section>
    );
  }

  return (
    <section className="space-y-4 pb-4">
      <header>
        <h1 className="flex items-center gap-2 text-xl font-semibold text-text">
          <LifeBuoy className="h-5 w-5" /> {t("title")}
        </h1>
        <p className="mt-1 text-sm text-muted">{t("subtitle")}</p>
      </header>

      {dealers.length > 1 ? (
        <div className="space-y-1.5">
          <p className="text-xs font-medium text-muted">{t("chooseDealer")}</p>
          <div className="flex flex-wrap gap-2">
            {dealers.map((d) => (
              <Chip
                key={d.dealer_id}
                active={selected?.dealer_id === d.dealer_id}
                onClick={() => setDealerId(d.dealer_id)}
                testId={`support-dealer-${d.dealer_id}`}
              >
                {d.dealer_name}
              </Chip>
            ))}
          </div>
        </div>
      ) : (
        <p className="text-sm text-muted">
          {t("dealer")}: <span className="font-medium text-text">{selected?.dealer_name}</span>
        </p>
      )}

      {ack && (
        <Card className="space-y-2 border-primary/40 bg-primary/5" data-testid="support-ack" role="status">
          <p className="font-semibold">{t("ackTitle")}</p>
          <p className="text-sm text-text">{ack.message}</p>
          <p className="text-xs text-muted">
            {t("caseNo", { no: ack.case_no })} · {t(`categoryLabel.${ack.category}`)}
          </p>
        </Card>
      )}

      <Card className="space-y-3">
        <h2 className="flex items-center gap-2 font-semibold">
          <MessageSquare className="h-4 w-4" /> {t("newRequest")}
        </h2>
        <form className="space-y-3" onSubmit={submit}>
          <label className="block space-y-1">
            <span className="text-sm text-muted">{t("category")}</span>
            <select
              aria-label={t("category")}
              className="h-11 w-full rounded-lg border border-border bg-surface px-3 text-sm text-text"
              data-testid="support-category"
              onChange={(e) => setCategory(e.target.value as "" | SupportCategory)}
              value={category}
            >
              <option value="">{t("categories.auto")}</option>
              {CATEGORIES.map((c) => (
                <option key={c} value={c}>
                  {t(`categories.${c}`)}
                </option>
              ))}
            </select>
          </label>
          <label className="block space-y-1">
            <span className="text-sm text-muted">{t("subject")}</span>
            <input
              className="h-11 w-full rounded-lg border border-border bg-surface px-3 text-sm text-text placeholder:text-muted"
              data-testid="support-subject"
              maxLength={200}
              onChange={(e) => setSubject(e.target.value)}
              placeholder={t("subjectPlaceholder")}
              value={subject}
            />
          </label>
          <label className="block space-y-1">
            <span className="text-sm text-muted">{t("description")}</span>
            <textarea
              className="min-h-24 w-full resize-y rounded-lg border border-border bg-surface px-3 py-2 text-sm text-text placeholder:text-muted"
              data-testid="support-description"
              maxLength={4000}
              onChange={(e) => setDescription(e.target.value)}
              placeholder={t("descriptionPlaceholder")}
              rows={4}
              value={description}
            />
          </label>
          <label className="block space-y-1">
            <span className="text-sm text-muted">{t("relatedJob")}</span>
            <select
              aria-label={t("relatedJob")}
              className="h-11 w-full rounded-lg border border-border bg-surface px-3 text-sm text-text"
              data-testid="support-job"
              onChange={(e) => setJobId(e.target.value)}
              value={jobId}
            >
              <option value="">{t("noJob")}</option>
              {(jobs ?? []).map((j) => (
                <option key={j.id} value={j.id}>
                  {t("jobNo", { no: j.job_no })} · {j.tractor_model}
                </option>
              ))}
            </select>
          </label>
          {submitError && (
            <p className="text-sm text-danger" role="alert">
              {submitError}
            </p>
          )}
          <Button
            className="w-full"
            data-testid="support-submit"
            disabled={submitting || !subject.trim() || !description.trim()}
            size="lg"
            type="submit"
          >
            {t(submitting ? "submitting" : "submit")}
          </Button>
        </form>
      </Card>

      {openCase ? (
        <Card className="space-y-3" data-testid="support-case-detail">
          <div className="flex items-start justify-between gap-2">
            <button
              className="inline-flex items-center gap-1 text-sm text-muted hover:text-text"
              data-testid="support-case-back"
              onClick={() => setOpenCase(null)}
              type="button"
            >
              <ArrowLeft className="h-4 w-4" /> {t("back")}
            </button>
            <Button
              aria-label={t("refresh")}
              onClick={() => openDetail(openCase.id)}
              size="sm"
              type="button"
              variant="outline"
            >
              <RefreshCw className="h-4 w-4" />
            </Button>
          </div>
          <div className="space-y-1">
            <p className="text-xs text-muted">
              {t("caseNo", { no: openCase.case_no })}
              {openCase.dealer_name ? ` · ${openCase.dealer_name}` : ""}
            </p>
            <h2 className="break-words text-lg font-semibold">{openCase.subject}</h2>
            <div className="flex flex-wrap gap-1.5">
              <Badge tone={statusTone(openCase.status)}>{supportLabel(t, "status", openCase.status)}</Badge>
              <Badge tone={priorityTone(openCase.priority)}>
                {supportLabel(t, "priority", openCase.priority)}
              </Badge>
              <Badge>{supportLabel(t, "categoryLabel", openCase.category)}</Badge>
            </div>
          </div>
          <ol className="space-y-2" data-testid="support-timeline">
            {openCase.events.map((e) => (
              <EventRow key={e.id} event={e} />
            ))}
          </ol>
          <form className="space-y-2" onSubmit={sendMessage}>
            <label className="block space-y-1">
              <span className="text-sm text-muted">{t("addMessage")}</span>
              <textarea
                className="min-h-20 w-full resize-y rounded-lg border border-border bg-surface px-3 py-2 text-sm text-text placeholder:text-muted"
                data-testid="support-message"
                maxLength={2000}
                onChange={(e) => setMessage(e.target.value)}
                placeholder={t("messagePlaceholder")}
                rows={3}
                value={message}
              />
            </label>
            {messageError && (
              <p className="text-sm text-danger" role="alert">
                {messageError}
              </p>
            )}
            <Button
              className="w-full"
              data-testid="support-message-send"
              disabled={sending || !message.trim()}
              size="lg"
              type="submit"
            >
              <Send className="h-4 w-4" /> {t(sending ? "sending" : "sendMessage")}
            </Button>
          </form>
        </Card>
      ) : (
        <Card className="space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h2 className="font-semibold">{t("myCases")}</h2>
            <Button
              aria-label={t("refresh")}
              onClick={() => {
                if (selected) {
                  loadCases(selected.customer_id);
                  loadParts(selected.customer_id, partQuery);
                }
              }}
              size="sm"
              type="button"
              variant="outline"
            >
              <RefreshCw className="h-4 w-4" />
            </Button>
          </div>
          {casesError && (
            <p className="text-sm text-danger" role="alert">
              {casesError}
            </p>
          )}
          {openError && (
            <p className="text-sm text-danger" role="alert">
              {openError}
            </p>
          )}
          {cases === null && !casesError && <LoadingSkeleton />}
          {cases && cases.length === 0 && (
            <Empty title={t("noCases")} body={t("noCasesBody")} />
          )}
          {cases && cases.length > 0 && (
            <ul className="space-y-2" data-testid="support-case-list">
              {cases.map((c) => (
                <li key={c.id}>
                  <button
                    className="w-full space-y-1 rounded-xl border border-border bg-surface p-3 text-left hover:border-primary"
                    data-testid="support-case-row"
                    onClick={() => openDetail(c.id)}
                    type="button"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <p className="break-words font-medium">
                        {t("caseNo", { no: c.case_no })} · {c.subject}
                      </p>
                      <span className="shrink-0 text-xs text-muted">{fmtDateTime(c.created_at)}</span>
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      <Badge tone={statusTone(c.status)}>{supportLabel(t, "status", c.status)}</Badge>
                      <Badge>{supportLabel(t, "categoryLabel", c.category)}</Badge>
                    </div>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Card>
      )}

      <Card className="space-y-2" data-testid="support-jobs">
        <h2 className="flex items-center gap-2 font-semibold">
          <Wrench className="h-4 w-4" /> {t("serviceJobs")}
        </h2>
        {jobs === null && <LoadingSkeleton />}
        {jobs && jobs.length === 0 && <p className="text-sm text-muted">{t("noJobs")}</p>}
        {jobs && jobs.length > 0 && (
          <ul className="space-y-2">
            {jobs.map((j) => (
              <li key={j.id} className="rounded-xl border border-border p-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="text-sm font-medium">
                    {t("jobNo", { no: j.job_no })} · {j.tractor_model}
                  </p>
                  <Badge>{supportLabel(t, "jobStatus", j.status)}</Badge>
                </div>
                <p className="mt-1 break-words text-sm text-muted">{j.complaint}</p>
              </li>
            ))}
          </ul>
        )}
      </Card>

      <Card className="space-y-2" data-testid="support-parts">
        <h2 className="font-semibold">{t("partsTitle")}</h2>
        <form className="flex items-end gap-2" onSubmit={searchParts}>
          <input
            aria-label={t("partsPlaceholder")}
            className="h-11 min-w-0 flex-1 rounded-lg border border-border bg-surface px-3 text-sm text-text placeholder:text-muted"
            data-testid="support-parts-query"
            maxLength={100}
            onChange={(e) => setPartQuery(e.target.value)}
            placeholder={t("partsPlaceholder")}
            value={partQuery}
          />
          <Button data-testid="support-parts-search" disabled={searchingParts} size="lg" type="submit" variant="outline">
            {t(searchingParts ? "searching" : "search")}
          </Button>
        </form>
        <p className="text-xs text-muted">{t("partsNote")}</p>
        {partsError && (
          <p className="text-sm text-danger" role="alert">
            {partsError}
          </p>
        )}
        {parts && parts.length === 0 && <p className="text-sm text-muted">{t("noParts")}</p>}
        {parts && parts.length > 0 && (
          <ul className="space-y-2" data-testid="support-parts-list">
            {parts.map((p) => (
              <li
                key={p.part_no}
                className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-border p-3"
              >
                <div className="min-w-0">
                  <p className="break-words text-sm font-medium">{p.description}</p>
                  <p className="font-mono text-xs text-muted">{p.part_no}</p>
                </div>
                <Badge tone={p.availability === "in_stock" ? "primary" : p.availability === "low_stock" ? "warm" : "danger"}>
                  {supportLabel(t, "availability", p.availability)}
                </Badge>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </section>
  );
}
