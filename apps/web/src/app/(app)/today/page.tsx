"use client";

import { ErrorState, LoadingSkeleton } from "@/components/ui/screen-state";
import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { Hand, Headset, IndianRupee, MessageCircle, Phone, Wrench } from "lucide-react";
import { apiJson } from "@/lib/api";
import { authStore, decodePrincipal } from "@/lib/auth";
import { Button, ButtonLink } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Empty } from "@/components/ui/empty";
import { OutcomeSheet } from "@/components/outcome-sheet";
import { fmtTime } from "@/lib/dates";
import { fmtDay, fmtInr } from "@/lib/money";
import type { Customer, Due, Lead, ServiceJob, Task } from "@/lib/types";

/** What a task is about: a lead follow-up, a service reminder, or a dues follow-up. */
interface Subject {
  title: string;
  subtitle?: string;
  href: string | null;
  phone: string | null;
  kind: "lead" | "service" | "dues" | "handoff";
}

interface Item {
  task: Task;
  subject: Subject | null;
}

async function loadSubject(task: Task): Promise<Subject | null> {
  try {
    if (task.due_id) {
      const d = await apiJson.get<Due>(`/v1/dues/${task.due_id}`);
      return {
        kind: "dues",
        title: d.customer_name,
        subtitle: `${fmtInr(d.balance)}${d.promised_on ? ` · ${fmtDay(d.promised_on)}` : ""}`,
        href: `/dues/${d.id}`,
        phone: d.customer_phone,
      };
    }
    if (task.service_job_id) {
      const j = await apiJson.get<ServiceJob>(`/v1/service/jobs/${task.service_job_id}`);
      return {
        kind: "service",
        title: j.customer_name,
        subtitle: `${j.tractor_model} · ${fmtDay(j.next_service_due_on)}`,
        href: `/service/${j.id}`,
        phone: j.customer_phone,
      };
    }
    if (task.lead_id) {
      const l = await apiJson.get<Lead>(`/v1/leads/${task.lead_id}`);
      if (task.type === "agent_handoff") {
        const c = await apiJson.get<Customer>(`/v1/customers/${l.customer_id}`);
        return {
          kind: "handoff", title: c.name, subtitle: l.model_interest ?? undefined,
          href: `/inbox/${l.customer_id}`, phone: c.phone,
        };
      }
      return { kind: "lead", title: l.model_interest ?? "", href: `/leads/${l.id}`, phone: null };
    }
  } catch {
    // fall through: show the task without its subject
  }
  return null;
}

const ICONS = { service: Wrench, dues: IndianRupee, handoff: Hand } as const;

export default function TodayPage() {
  const t = useTranslations("today");
  const st = useTranslations("support");
  const router = useRouter();
  const [items, setItems] = useState<Item[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadFailed, setLoadFailed] = useState(false);
  const [outcomeFor, setOutcomeFor] = useState<Task | null>(null);
  const role = decodePrincipal(authStore.access)?.role ?? "";
  const canSupport = ["owner", "sales", "service"].includes(role);
  const supportLink = canSupport ? (
    <ButtonLink href="/support" size="sm" variant="outline" data-testid="open-support-inbox">
      <Headset className="h-4 w-4" /> {st("openSupport")}
    </ButtonLink>
  ) : null;

  const load = useCallback(async () => {
    setLoading(true);
    setLoadFailed(false);
    try {
      const tasks = await apiJson.get<Task[]>("/v1/tasks/today");
      setItems(await Promise.all(tasks.map(async (task) => ({ task, subject: await loadSubject(task) }))));
    } catch {
      setLoadFailed(true);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  if (loadFailed) return <ErrorState onRetry={load} />;
  if (loading) return <LoadingSkeleton />;
  if (items.length === 0) {
    return (
      <>
        {supportLink && <header className="mb-3 flex items-start justify-between gap-2"><h1 className="text-xl font-semibold">{t("title")}</h1>{supportLink}</header>}
        <Empty
          title={t("empty")}
          body={t("emptyBody")}
          action={
            ["owner", "sales"].includes(role) ? (
              <ButtonLink href="/leads/new">{t("addLead")}</ButtonLink>
            ) : undefined
          }
        />
      </>
    );
  }

  return (
    <>
      <header className="mb-3 flex flex-wrap items-start justify-between gap-2">
        <h1 className="text-xl font-semibold">{t("title")}</h1>
        {supportLink}
      </header>
      <div className="space-y-3">
        {items.map(({ task, subject }) => {
          const Icon = subject && subject.kind !== "lead" ? ICONS[subject.kind] : null;
          return (
            <Card key={task.id} className="space-y-3" data-testid="today-task">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <p className="flex items-center gap-1.5 text-xs text-muted">
                    {Icon && <Icon className="h-3.5 w-3.5" />}
                    {t(`kind.${task.type}`)}
                  </p>
                  <p className="font-medium">{subject?.title || t("openLead")}</p>
                  {subject?.subtitle && <p className="text-sm text-muted">{subject.subtitle}</p>}
                  <p className="text-sm text-muted">{t("due", { time: fmtTime(task.due_at) })}</p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                {subject?.kind === "handoff" && subject.href ? (
                  <Link href={subject.href} className="flex-1">
                    <Button className="w-full" data-testid="open-handoff">
                      <MessageCircle className="h-4 w-4" /> {t("openChat")}
                    </Button>
                  </Link>
                ) : (
                  <Button variant="outline" onClick={() => setOutcomeFor(task)} className="flex-1">
                    {t("markOutcome")}
                  </Button>
                )}
                {subject?.phone && (
                  <a href={`tel:${subject.phone}`}>
                    <Button variant="ghost" aria-label={t("call")}>
                      <Phone className="h-4 w-4" />
                    </Button>
                  </a>
                )}
                {subject?.href && subject.kind !== "handoff" && (
                  <ButtonLink href={subject.href} variant="ghost" aria-label={t("open")}>
                      {subject.kind === "lead" ? <MessageCircle className="h-4 w-4" /> : t("open")}
                    </ButtonLink>
                )}
              </div>
            </Card>
          );
        })}
      </div>
      {outcomeFor && (
        <OutcomeSheet
          task={outcomeFor}
          onDone={(outcome) => {
            const due = outcomeFor.due_id;
            setOutcomeFor(null);
            // "paid" on a dues call: go straight to recording the payment
            if (outcome === "paid" && due) router.push(`/dues/${due}`);
            else load();
          }}
          onCancel={() => setOutcomeFor(null)}
        />
      )}
    </>
  );
}
