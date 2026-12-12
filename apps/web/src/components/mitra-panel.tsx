"use client";

import { useCallback, useEffect, useState } from "react";
import { useTranslations } from "next-intl";
import { Bot, Hand, RotateCcw, Info } from "lucide-react";
import { apiJson } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Sheet } from "@/components/ui/sheet";
import { fmtDateTime } from "@/lib/dates";
import { cn } from "@/lib/utils";
import type { AgentRun, Conversation, ConversationMessage } from "@/lib/types";

/** Mitra on a lead: the WhatsApp thread, take over / give back, "Why this reply?". */
export function MitraPanel({ leadId, onChange }: { leadId: string; onChange?: () => void }) {
  const t = useTranslations("mitra");
  const [conv, setConv] = useState<Conversation | null>(null);
  const [runs, setRuns] = useState<AgentRun[]>([]);
  const [busy, setBusy] = useState(false);
  const [openRun, setOpenRun] = useState<string | null>(null);

  const load = useCallback(async () => {
    const [c, r] = await Promise.all([
      apiJson.get<Conversation>(`/v1/leads/${leadId}/conversation`),
      apiJson.get<AgentRun[]>(`/v1/leads/${leadId}/agent-runs`),
    ]);
    setConv(c);
    setRuns(r);
  }, [leadId]);

  useEffect(() => { load(); }, [load]);

  async function toggle() {
    if (!conv) return;
    setBusy(true);
    try {
      const path = conv.needs_human ? "hand-back" : "take-over";
      await apiJson.post(`/v1/leads/${leadId}/agent/${path}`, {});
      await load();
      onChange?.();
    } finally {
      setBusy(false);
    }
  }

  if (!conv) return null;
  const selected = runs.find((r) => r.id === openRun) ?? null;

  return (
    <section className="mt-5" data-testid="mitra-panel">
      <div className="mb-2 flex items-center justify-between gap-2">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-muted">{t("title")}</h2>
        <Button
          size="sm"
          variant={conv.needs_human ? "secondary" : "outline"}
          onClick={toggle}
          disabled={busy}
          data-testid="mitra-toggle"
        >
          {conv.needs_human ? <RotateCcw className="h-4 w-4" /> : <Hand className="h-4 w-4" />}
          {conv.needs_human ? t("handBack") : t("takeOver")}
        </Button>
      </div>
      <p className="mb-3 text-xs text-muted">{conv.needs_human ? t("pausedNote") : t("activeNote")}</p>

      {conv.summary && (
        <Card className="mb-3 p-3">
          <p className="text-xs text-muted">{t("summary")}</p>
          <p className="mt-1 text-sm">{conv.summary}</p>
        </Card>
      )}

      {conv.messages.length === 0 ? (
        <p className="text-sm text-muted">{t("noChat")}</p>
      ) : (
        <ol className="space-y-2" data-testid="mitra-thread">
          {conv.messages.map((m) => {
            const runId = m.agent_run_id;
            return <Bubble key={m.id} m={m} onWhy={runId ? () => setOpenRun(runId) : undefined} />;
          })}
        </ol>
      )}

      <Sheet open={openRun !== null} onOpenChange={(o) => !o && setOpenRun(null)} title={t("whyTitle")}>
        {selected ? <RunDetails run={selected} /> : <p className="text-sm text-muted">{t("noRun")}</p>}
      </Sheet>
    </section>
  );
}

function Bubble({ m, onWhy }: { m: ConversationMessage; onWhy?: () => void }) {
  const t = useTranslations("mitra");
  const inbound = m.direction === "inbound";
  const who =
    m.sender === "mitra" ? t("name") : m.sender === "mitra_sequence" ? t("sequence") : m.sender === "staff" ? t("staff") : t("customer");
  return (
    <li className={cn("flex", inbound ? "justify-start" : "justify-end")}>
      <div
        className={cn(
          "max-w-[85%] rounded-2xl px-3 py-2 text-sm",
          inbound ? "bg-black/5" : m.sender === "staff" ? "bg-secondary/20" : "bg-primary/10",
        )}
      >
        <div className="mb-0.5 flex items-center gap-1 text-[11px] text-muted">
          {(m.sender === "mitra" || m.sender === "mitra_sequence") && <Bot className="h-3 w-3" />}
          <span>{who}</span>
          <span>· {fmtDateTime(m.occurred_at)}</span>
        </div>
        {m.content ? (
          <p className="whitespace-pre-wrap">{m.content}</p>
        ) : m.template_name ? (
          <p className="italic text-muted">{t("template", { name: m.template_name })}</p>
        ) : (
          <p className="italic text-muted">[media]</p>
        )}
        {onWhy && (
          <button
            onClick={onWhy}
            className="mt-1 inline-flex items-center gap-1 text-xs text-primary hover:underline"
            data-testid="mitra-why"
          >
            <Info className="h-3 w-3" /> {t("why")}
          </button>
        )}
      </div>
    </li>
  );
}

function RunDetails({ run }: { run: AgentRun }) {
  const t = useTranslations("mitra");
  const reason = (key: string) => {
    try { return t(`reasons.${key}`); } catch { return key; }
  };
  const row = (label: string, value: React.ReactNode) => (
    <div className="flex justify-between gap-3 border-b border-border py-1.5 text-sm last:border-0">
      <span className="text-muted">{label}</span>
      <span className="text-right">{value}</span>
    </div>
  );
  return (
    <div className="max-h-[70vh] space-y-3 overflow-y-auto" data-testid="mitra-why-sheet">
      {run.handoff_reason && (
        <div>
          <p className="text-xs text-muted">{t("handoff")}</p>
          <Badge tone="danger">{reason(run.handoff_reason)}</Badge>
        </div>
      )}
      <div>
        {run.intent &&
          row(
            t("intent"),
            <>
              {run.intent}
              {run.intent_confidence != null && (
                <span className="text-muted"> · {t("confidence", { value: Math.round(run.intent_confidence * 100) })}</span>
              )}
            </>,
          )}
        {run.language && row(t("language"), run.language)}
        {Object.keys(run.lead_changes).length > 0 &&
          row(t("changes"), Object.entries(run.lead_changes).map(([k, v]) => `${k}: ${v}`).join(", "))}
        {run.model && row(t("model"), `${run.model} (${run.prompt_version ?? "?"})`)}
        {run.cost_usd != null && row(t("cost"), `$${Number(run.cost_usd).toFixed(4)}`)}
        {run.latency_ms != null && row(t("time"), t("seconds", { value: (run.latency_ms / 1000).toFixed(1) }))}
      </div>
      <div>
        <p className="text-xs text-muted">{t("documents")}</p>
        {run.documents.length === 0 ? (
          <p className="text-sm">{t("noDocuments")}</p>
        ) : (
          <ul className="list-disc pl-5 text-sm">
            {run.documents.map((d) => <li key={d.id}>{d.title}</li>)}
          </ul>
        )}
      </div>
      {run.guard_trips.length > 0 && (
        <div>
          <p className="text-xs text-muted">{t("guardTrips")}</p>
          <ul className="text-sm">
            {run.guard_trips.map((g, i) => (
              <li key={i}>{reason(`${g.guard}_${g.rule}`)}: <code className="text-xs">{g.match}</code></li>
            ))}
          </ul>
        </div>
      )}
      {run.error && row(t("error"), <code className="text-xs">{run.error}</code>)}
    </div>
  );
}
