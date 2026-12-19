"use client";

import { ErrorState, LoadingSkeleton } from "@/components/ui/screen-state";
import { useCallback, useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { useTranslations } from "next-intl";
import { Phone, MessageCircle, ArrowLeft, CalendarClock, Hand, MessagesSquare } from "lucide-react";
import Link from "next/link";
import { apiJson } from "@/lib/api";
import { errText } from "@/lib/errors";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { LeadStockFits } from "@/components/stock-matches";
import { Timeline } from "@/components/timeline";
import { TransitionSheet } from "@/components/transition-sheet";
import { fmtDateTime, fmtPhone } from "@/lib/dates";
import { addDaysIso, todayIst } from "@/lib/money";
import type { Customer, Lead, LeadEvent } from "@/lib/types";

export default function LeadDetail() {
  const t = useTranslations("leadDetail");
  const sourceT = useTranslations("source");
  const stageT = useTranslations("stage");
  const { id } = useParams<{ id: string }>();
  const [lead, setLead] = useState<Lead | null>(null);
  const [customer, setCustomer] = useState<Customer | null>(null);
  const [events, setEvents] = useState<LeadEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadFailed, setLoadFailed] = useState(false);
  const [transitionOpen, setTransitionOpen] = useState(false);
  const [fuDate, setFuDate] = useState(addDaysIso(todayIst(), 1));
  const [fuBusy, setFuBusy] = useState(false);
  const [fuMsg, setFuMsg] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setLoadFailed(false);
    try {
      const l = await apiJson.get<Lead>(`/v1/leads/${id}`);
      setLead(l);
      const [c, ev] = await Promise.all([
        apiJson.get<Customer>(`/v1/customers/${l.customer_id}`),
        apiJson.get<LeadEvent[]>(`/v1/leads/${id}/events`),
      ]);
      setCustomer(c);
      setEvents(ev);
    } catch {
      setLoadFailed(true);
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => { load(); }, [load]);

  if (loadFailed) return <ErrorState onRetry={load} />;
  if (loading) return <LoadingSkeleton />;
  if (!lead || !customer) return <p className="text-muted">—</p>;

  const phoneHref = `tel:${customer.phone}`;
  const waHref = `https://wa.me/${customer.phone.replace(/\D/g, "")}`;

  return (
    <>
      <Link href="/leads" className="mb-3 inline-flex items-center gap-1 text-sm text-muted hover:text-text">
        <ArrowLeft className="h-4 w-4" /> {t("back")}
      </Link>
      <Card className="space-y-2" data-testid="lead-card">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h1 className="text-xl font-semibold">{customer.name}</h1>
            <p className="text-sm text-muted">{fmtPhone(customer.phone)}</p>
          </div>
          <Badge
            tone={lead.stage === "won" ? "primary" : lead.stage === "lost" ? "dead" : "default"}
            data-testid="lead-stage"
          >
            {stageT(lead.stage)}
          </Badge>
        </div>
        <p className="text-sm"><span className="text-muted">{t("model")}: </span>{lead.model_interest ?? "—"}</p>
        <p className="text-sm"><span className="text-muted">{t("source")}: </span>{sourceT(lead.source)}</p>
        <p className="text-sm"><span className="text-muted">{t("nextAt")}: </span>{fmtDateTime(lead.next_action_at)}</p>
      </Card>

      {/* Follow-up reminder scheduler */}
      {lead.stage !== "won" && lead.stage !== "lost" && (
        <Card className="mt-3 space-y-2 p-3">
          <h2 className="flex items-center gap-2 text-sm font-semibold">
            <CalendarClock className="h-4 w-4" /> {t("followUp")}
          </h2>
          {lead.next_action_at && (
            <p className="text-sm text-muted">{t("currentFollowUp", { date: fmtDateTime(lead.next_action_at) })}</p>
          )}
          <div className="flex items-end gap-2">
            <Input type="date" min={todayIst()} value={fuDate}
              onChange={(e) => setFuDate(e.target.value)} className="flex-1" />
            <Button size="sm" disabled={fuBusy || !fuDate} onClick={async () => {
              setFuBusy(true);
              setFuMsg(null);
              try {
                const d = new Date(fuDate + "T10:00:00+05:30");
                const res = await apiJson.post<{ lead: Lead }>(`/v1/leads/${id}/follow-up`, { date: d.toISOString() });
                setLead(res.lead);
                setFuMsg(t("followUpSet"));
                load();
              } catch (e) {
                setFuMsg(errText(t, e));
              } finally {
                setFuBusy(false);
              }
            }}>{t("schedule")}</Button>
          </div>
          {fuMsg && <p className="text-xs text-primary">{fuMsg}</p>}
        </Card>
      )}

      <Link href={`/inbox/${lead.customer_id}`} data-testid="lead-chat-link"
        className={`mt-3 flex items-center justify-between gap-2 rounded-xl border px-3 py-2 text-sm ${
          lead.needs_human ? "border-accent bg-accent/10" : "border-border hover:bg-subtle"}`}>
        <span className="flex items-center gap-2">
          {lead.needs_human ? <Hand className="h-4 w-4 text-accent" /> : <MessagesSquare className="h-4 w-4" />}
          {lead.needs_human ? t("rivaHandedOff") : t("whatsappChat")}
        </span>
        <span className="text-xs text-muted">{t("openChat")}</span>
      </Link>

      <LeadStockFits lead={lead} onLeadChange={(l) => { setLead(l); load(); }} />

      <h2 className="mt-5 mb-2 text-sm font-semibold uppercase tracking-wide text-muted">{t("timeline")}</h2>
      <Timeline events={events} />

      <div className="fixed inset-x-0 bottom-16 z-30 border-t border-border bg-surface/95 px-4 py-3 backdrop-blur md:static md:mt-6 md:border-0 md:bg-transparent md:p-0">
        <div className="mx-auto flex max-w-5xl items-center gap-2">
          <a href={phoneHref} className="flex-1">
            <Button variant="outline" className="w-full"><Phone className="h-4 w-4" /> {t("call")}</Button>
          </a>
          <a href={waHref} target="_blank" rel="noreferrer" className="flex-1">
            <Button variant="outline" className="w-full"><MessageCircle className="h-4 w-4" /> {t("whatsapp")}</Button>
          </a>
          <Button onClick={() => setTransitionOpen(true)} className="flex-1" data-testid="open-transition">
            {t("moveStage")}
          </Button>
        </div>
      </div>

      {transitionOpen && (
        <TransitionSheet
          lead={lead}
          onDone={() => { setTransitionOpen(false); load(); }}
          onCancel={() => setTransitionOpen(false)}
        />
      )}
    </>
  );
}
