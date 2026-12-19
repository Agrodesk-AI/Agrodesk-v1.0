"use client";

import { ErrorState, LoadingSkeleton } from "@/components/ui/screen-state";
import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useTranslations } from "next-intl";
import { ArrowLeft, Bot, ChevronDown, Clock, Hand, Image, Mail, Mic, Phone, Send, UserCheck } from "lucide-react";
import { apiJson, apiMediaUpload, ApiError } from "@/lib/api";
import { authStore, decodePrincipal } from "@/lib/auth";
import { errText } from "@/lib/errors";
import { Badge } from "@/components/ui/badge";
import { Button, ButtonLink } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { fmtDateTime, fmtPhone, fmtTime } from "@/lib/dates";
import { newClientKey, notifyInboxChanged, reasonText } from "@/lib/inbox";
import { useInboxWs } from "@/lib/use-inbox-ws";
import { cn } from "@/lib/utils";
import type { AgentRunDetail, InboxItem, InboxThread, StaffMember } from "@/lib/types";

function RunNote({ run }: { run: AgentRunDetail }) {
  const t = useTranslations("inbox");
  const [open, setOpen] = useState(false);
  const label =
    run.outcome === "handoff"
      ? t("run.handoff", { reason: reasonText(t, run.reason) })
      : t.has(`run.${run.outcome}`) ? t(`run.${run.outcome}`) : run.outcome;
  return (
    <div className="mt-1 text-xs text-muted" data-testid="run-note">
      <button type="button" onClick={() => setOpen((o) => !o)}
        className="inline-flex items-center gap-1 hover:text-text" aria-expanded={open}>
        <Bot className="h-3 w-3" /> {label}
        <span className="underline">{t("why")}</span>
        <ChevronDown className={cn("h-3 w-3 transition", open && "rotate-180")} />
      </button>
      {open && (
        <div className="mt-1 space-y-1 rounded-lg border border-border bg-surface p-2" data-testid="run-detail">
          <ol className="flex flex-wrap gap-1">
            {run.trace.map((step, i) => (
              <li key={i} className="rounded bg-subtle px-1.5 py-0.5 font-mono text-[11px]">{step}</li>
            ))}
          </ol>
          <p>
            {[
              run.intent && `${t("intent")}: ${run.intent}`,
              run.model,
              run.prompt_version,
              `${run.latency_ms} ms`,
              run.tokens_in + run.tokens_out > 0 && `${run.tokens_in}+${run.tokens_out} tok`,
            ].filter(Boolean).join(" · ")}
          </p>
        </div>
      )}
    </div>
  );
}

function isImageUrl(url: string): boolean {
  return /\.(jpe?g|png|gif|webp)(\?|$)/i.test(url) || /image/i.test(url);
}

function isAudioUrl(url: string): boolean {
  return /\.(ogg|opus|mp3|m4a|amr|wav|aac)(\?|$)/i.test(url) || /audio|voice|ptt/i.test(url);
}

function MediaBlock({ item }: { item: InboxItem }) {
  const t = useTranslations("inbox");
  const previewable = item.media_url && /^(?:https?:\/\/|\/(?!\/))/i.test(item.media_url);
  if (!previewable || !item.media_url) {
    if (!item.media_kind || item.text || item.transcript) return null;
    return (
      <span className="inline-flex items-center gap-1.5 italic text-muted">
        {t("media." + item.media_kind)}
      </span>
    );
  }
  if (isImageUrl(item.media_url)) {
    return (
      <div className="mb-1">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={item.media_url}
          alt={t("media.photo")}
          className="max-h-48 max-w-full rounded-lg object-cover"
        />
      </div>
    );
  }
  if (isAudioUrl(item.media_url)) {
    return (
      <div className="mb-1 flex items-center gap-2">
        <Mic className="h-4 w-4 shrink-0 text-muted" />
        <audio controls preload="none" className="h-8 max-w-full">
          <source src={item.media_url} />
        </audio>
      </div>
    );
  }
  return (
    <a href={item.media_url} target="_blank" rel="noreferrer"
      className="mb-1 inline-flex items-center gap-1 text-sm text-primary underline">
      <Image className="h-4 w-4" /> {t("media.attachment")}
    </a>
  );
}

function Bubble({ item }: { item: InboxItem }) {
  const t = useTranslations("inbox");
  const mine = item.author !== "customer";
  const who =
    item.author === "staff" ? (item.staff_name ?? t("author.staff")) : t(`author.${item.author}`);
  const failed = item.status === "rejected" || item.status === "failed";
  return (
    <li className={cn("flex", mine ? "justify-end" : "justify-start")} data-testid="inbox-item">
      <div className={cn("max-w-[85%]", mine && "text-right")}>
        <div
          className={cn(
            "inline-block whitespace-pre-wrap rounded-2xl px-3 py-2 text-left text-sm",
            !mine && "rounded-bl-sm bg-surface border border-border",
            item.author === "riva" && "rounded-br-sm bg-primary/10",
            item.author === "staff" && "rounded-br-sm bg-secondary/25",
            item.author === "system" && "rounded-br-sm bg-subtle text-muted",
          )}
        >
          <MediaBlock item={item} />
          {item.text && item.text !== "[media]" && item.text}
          {item.transcript && !item.text && (
            <p className="italic text-muted">{item.transcript}</p>
          )}
        </div>
        <p className="mt-0.5 text-[11px] text-muted">
          {mine && <span className="font-medium">{who} · </span>}
          {fmtTime(item.at)}
          {item.kind === "outbox" && item.status === "queued" && ` · ${t("queued")}`}
          {failed && (
            <span className="text-danger"> · {t("notSent")}{item.error ? `: ${reasonText(t, item.error)}` : ""}</span>
          )}
        </p>
        {item.run && <RunNote run={item.run} />}
      </div>
    </li>
  );
}

export default function InboxThreadPage() {
  const { customerId } = useParams<{ customerId: string }>();
  const t = useTranslations("inbox");
  const [th, setTh] = useState<InboxThread | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [body, setBody] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const keyRef = useRef<string | null>(null); // kept across retries of one send
  const endRef = useRef<HTMLDivElement>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const isOwner = decodePrincipal(authStore.access)?.role === "owner";
  const [staff, setStaff] = useState<StaffMember[]>([]);
  const [showAssign, setShowAssign] = useState(false);

  const load = useCallback(async () => {
    setLoadError(null);
    try {
      setTh(await apiJson.get<InboxThread>(`/v1/inbox/${customerId}`));
    } catch (e) {
      setLoadError(e instanceof ApiError && e.status === 404 ? t("notFound") : t("loadFailed"));
    }
  }, [customerId, t]);

  useEffect(() => {
    load();
    const id = window.setInterval(load, 60_000); // fallback if WS disconnects
    return () => window.clearInterval(id);
  }, [load]);

  // Real-time push from WS replaces the aggressive 15s poll
  useInboxWs(load);
  // owner loads staff list for the assign dropdown
  useEffect(() => {
    if (!isOwner) return;
    apiJson.get<StaffMember[]>("/v1/users").then(setStaff).catch(() => {});
  }, [isOwner]);
  const count = th?.items.length ?? 0;
  useEffect(() => {
    endRef.current?.scrollIntoView({ block: "end" });
  }, [count]);

  async function setOwner(action: "take-over" | "resume-agent") {
    setBusy(true);
    setError(null);
    try {
      await apiJson.post(`/v1/inbox/${customerId}/${action}`, {});
      notifyInboxChanged();
      await load();
    } catch (e) {
      setError(errText(t, e));
    } finally {
      setBusy(false);
    }
  }

  // assign a staff member to this chat (owner only)
  async function assignTo(userId: string) {
    setBusy(true);
    setError(null);
    setShowAssign(false);
    try {
      await apiJson.post(`/v1/inbox/${customerId}/assign`, { user_id: userId });
      notifyInboxChanged();
      await load();
    } catch (e) {
      setError(errText(t, e));
    } finally {
      setBusy(false);
    }
  }

  async function send() {
    const text = body.trim();
    if (!text) return;
    keyRef.current ??= newClientKey();
    setBusy(true);
    setError(null);
    try {
      await apiJson.post(`/v1/inbox/${customerId}/reply`, { body: text, client_key: keyRef.current });
      keyRef.current = null;
      setBody("");
      notifyInboxChanged();
      await load();
    } catch (e) {
      // 409s are final for this text; network errors keep the key so a retry can't double-send.
      if (e instanceof ApiError) keyRef.current = null;
      setError(e instanceof ApiError ? errText(t, e) : t("offline"));
    } finally {
      setBusy(false);
    }
  }

  // Send a template message to re-open the 24h window
  async function sendTemplate() {
    const text = body.trim();
    if (!text) return;
    keyRef.current ??= newClientKey();
    setBusy(true);
    setError(null);
    try {
      await apiJson.post(`/v1/inbox/${customerId}/reply-template`, { body: text, client_key: keyRef.current });
      keyRef.current = null;
      setBody("");
      notifyInboxChanged();
      await load();
    } catch (e) {
      if (e instanceof ApiError) keyRef.current = null;
      setError(e instanceof ApiError ? errText(t, e) : t("offline"));
    } finally {
      setBusy(false);
    }
  }

  async function sendPhoto(file: File) {
    const ck = newClientKey();
    setBusy(true);
    setError(null);
    try {
      const fd = new FormData();
      fd.append("caption", body.trim());
      fd.append("client_key", ck);
      await apiMediaUpload(`/v1/inbox/${customerId}/reply-media`, file, fd);
      setBody("");
      notifyInboxChanged();
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? errText(t, e) : t("offline"));
    } finally {
      setBusy(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  }

  if (loadError) return <ErrorState message={loadError} onRetry={load} />;
  if (!th) return <LoadingSkeleton />;

  const canSend = th.window_open && !th.opted_out;
  const canTemplate = !th.window_open && !th.opted_out && th.consent_whatsapp;
  return (
    <div className="pb-40 md:pb-6">
      <Link href="/inbox" className="mb-3 inline-flex items-center gap-1 text-sm text-muted hover:text-text">
        <ArrowLeft className="h-4 w-4" /> {t("back")}
      </Link>
      <Card className="space-y-2" data-testid="thread-header">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h1 className="text-xl font-semibold">{th.customer_name}</h1>
            <p className="text-sm text-muted">{fmtPhone(th.phone)}</p>
          </div>
          <div className="flex items-center gap-1">
            <a href={`tel:${th.phone}`}>
              <Button variant="ghost" aria-label={t("call")}><Phone className="h-4 w-4" /></Button>
            </a>
            {th.lead_id && (
              <ButtonLink href={`/leads/${th.lead_id}`} variant="outline" size="sm">{t("openLead")}</ButtonLink>
            )}
          </div>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-subtle p-2">
          <p className="flex items-center gap-1.5 text-sm" data-testid="owner-state">
            {th.needs_human ? <Hand className="h-4 w-4 text-accent" /> : <Bot className="h-4 w-4 text-primary" />}
            {!th.agent_enabled ? t("agentOff") : th.needs_human ? t("youOwn") : t("rivaOwns")}
          </p>
          {th.lead_id && th.agent_enabled && (
            th.needs_human ? (
              <Button size="sm" variant="outline" disabled={busy} onClick={() => setOwner("resume-agent")}
                data-testid="resume-agent">
                <Bot className="h-4 w-4" /> {t("resume")}
              </Button>
            ) : (
              <Button size="sm" variant="outline" disabled={busy} onClick={() => setOwner("take-over")}
                data-testid="take-over">
                <Hand className="h-4 w-4" /> {t("takeOver")}
              </Button>
            )
          )}
        </div>
        {th.needs_human && th.agent_enabled && <p className="text-xs text-muted">{t("resumeHint")}</p>}
        {/* assigned-to display + owner assign dropdown */}
        <div className="flex items-center justify-between gap-2">
          <p className="flex items-center gap-1.5 text-sm text-muted">
            <UserCheck className="h-4 w-4" />
            {th.owner_user_name ? t("assignedTo", { name: th.owner_user_name }) : t("unassigned")}
          </p>
          {isOwner && (
            <div className="relative">
              <Button size="sm" variant="outline" disabled={busy} onClick={() => setShowAssign((o) => !o)}
                data-testid="assign-btn">
                {t("assign")}
              </Button>
              {showAssign && (
                <div className="absolute right-0 top-full z-40 mt-1 w-48 rounded-xl border border-border bg-surface p-1 shadow-lg"
                  data-testid="assign-dropdown">
                  {staff
                    .filter((u) => u.active && (u.role === "owner" || u.role === "sales"))
                    .map((u) => (
                      <button key={u.id} type="button"
                        className="w-full rounded-lg px-3 py-1.5 text-left text-sm hover:bg-subtle"
                        onClick={() => assignTo(u.id)}>
                        {u.name}
                        <span className="ml-1 text-xs text-muted">({u.role})</span>
                      </button>
                    ))}
                </div>
              )}
            </div>
          )}
        </div>
      </Card>

      {th.items.length === 0 ? (
        <p className="mt-6 text-center text-sm text-muted">{t("noMessages")}</p>
      ) : (
        <ol className="mt-4 space-y-3" data-testid="thread">
          {th.items.map((it) => <Bubble key={`${it.kind}-${it.id}`} item={it} />)}
        </ol>
      )}
      <div ref={endRef} />

      <div className="fixed inset-x-0 bottom-16 z-30 border-t border-border bg-surface/95 px-4 py-3 backdrop-blur md:static md:mt-6 md:border-0 md:bg-transparent md:p-0">
        <div className="mx-auto max-w-5xl space-y-1.5">
          {canSend ? (
            <>
              <div className="flex items-end gap-2">
                <textarea
                  value={body}
                  onChange={(e) => setBody(e.target.value.slice(0, 1000))}
                  rows={2}
                  placeholder={t("replyPlaceholder")}
                  className="min-h-11 flex-1 resize-none rounded-xl border border-border bg-surface px-3 py-2 text-sm outline-none focus:border-primary"
                  data-testid="reply-box"
                />
                {/* Photo attach button */}
                <input ref={fileRef} type="file" accept="image/jpeg,image/png,image/webp"
                  className="hidden" data-testid="photo-input"
                  onChange={(e) => { const f = e.target.files?.[0]; if (f) sendPhoto(f); }} />
                <Button variant="ghost" disabled={busy}
                  onClick={() => fileRef.current?.click()}
                  aria-label={t("sendPhoto")} data-testid="photo-btn">
                  <Image className="h-4 w-4" />
                </Button>
                <Button disabled={busy || !body.trim()} onClick={send} aria-label={t("send")} data-testid="reply-send">
                  <Send className="h-4 w-4" />
                </Button>
              </div>
              <p className="text-[11px] text-muted">
                {th.window_closes_at && t("windowUntil", { time: fmtDateTime(th.window_closes_at) })}
                {!th.needs_human && th.lead_id && ` · ${t("replyTakesOver")}`}
              </p>
            </>
          ) : canTemplate ? (
            <>
              <p className="flex items-center gap-1.5 text-sm text-muted">
                <Clock className="h-4 w-4" /> {t("windowClosedTemplate")}
              </p>
              <div className="flex items-end gap-2">
                <textarea
                  value={body}
                  onChange={(e) => setBody(e.target.value.slice(0, 200))}
                  rows={2}
                  maxLength={200}
                  placeholder={t("templatePlaceholder")}
                  className="min-h-11 flex-1 resize-none rounded-xl border border-border bg-surface px-3 py-2 text-sm outline-none focus:border-primary"
                  data-testid="template-box"
                />
                <Button disabled={busy || !body.trim()} onClick={sendTemplate}
                  aria-label={t("sendTemplate")} data-testid="template-send">
                  <Mail className="h-4 w-4 mr-1" /> {t("sendTemplate")}
                </Button>
              </div>
              <p className="text-[11px] text-muted">{t("templateHint")}</p>
            </>
          ) : (
            <p className="flex items-center gap-1.5 text-sm text-muted" data-testid="composer-closed">
              <Clock className="h-4 w-4" /> {th.opted_out ? t("optedOutNote") : t("windowClosedNote")}
            </p>
          )}
          {error && <p className="text-sm text-danger">{error}</p>}
        </div>
      </div>
    </div>
  );
}
