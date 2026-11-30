"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import { Ban, Eye, ImageOff, Pencil, Send, ThumbsDown, ThumbsUp, Users } from "lucide-react";
import { apiJson, ApiError, mediaUrl } from "@/lib/api";
import { errText } from "@/lib/errors";
import { newClientKey } from "@/lib/inbox";
import { fmtInr } from "@/lib/money";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Sheet } from "@/components/ui/sheet";
import type { Lead, LeadStockMatch, MatchReason, StockLeadMatch, StockLink } from "@/lib/types";

function Reasons({ reasons }: { reasons: MatchReason[] }) {
  const t = useTranslations("stockMatch");
  if (reasons.length === 0) return null;
  return (
    <div className="flex flex-wrap gap-1">
      {reasons.map((r) => <Badge key={r} tone="primary">{t(`reason.${r}`)}</Badge>)}
    </div>
  );
}

function LinkState({ link }: { link: StockLink | null }) {
  const t = useTranslations("stockMatch");
  if (!link) return null;
  return (
    <p className="flex flex-wrap items-center gap-1.5 text-xs text-muted" data-testid="link-state">
      {link.revoked_at && <Badge tone="dead">{t("status.revoked")}</Badge>}
      {link.status === "interested" && <Badge tone="hot">{t("status.interested")}</Badge>}
      {link.status === "not_interested" && <Badge tone="dead">{t("status.not_interested")}</Badge>}
      {link.share_count > 0 && <span>{t("sharedN", { n: link.share_count })}</span>}
      {link.share_count > 0 && !link.revoked_at && (
        link.view_count > 0 ? (
          <span className="flex items-center gap-1 font-medium text-primary">
            <Eye className="h-3 w-3" /> {t("openedN", { n: link.view_count })}
          </span>
        ) : <span>{t("notOpened")}</span>
      )}
    </p>
  );
}

/** Share + interested / not interested for one lead x item pair. */
function PairActions({
  stockId, leadId, link, canShare, shareHint, onDone,
}: {
  stockId: string; leadId: string; link: StockLink | null;
  canShare: boolean; shareHint?: string | null; onDone(): void;
}) {
  const t = useTranslations("stockMatch");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const keyRef = useRef<string | null>(null);

  async function share() {
    keyRef.current ??= newClientKey();
    setBusy(true);
    setMsg(null);
    try {
      const r = await apiJson.post<{ channel: string }>(`/v1/stock/${stockId}/share`, {
        lead_id: leadId, client_key: keyRef.current,
      });
      keyRef.current = null;
      setMsg({ ok: true, text: r.channel === "wa_template" ? t("sentTemplate") : t("sent") });
      onDone();
    } catch (e) {
      if (e instanceof ApiError) keyRef.current = null;
      setMsg({ ok: false, text: errText(t, e) });
    } finally {
      setBusy(false);
    }
  }

  async function mark(status: "interested" | "not_interested") {
    setBusy(true);
    setMsg(null);
    try {
      await apiJson.post(`/v1/stock/${stockId}/interest`, { lead_id: leadId, status });
      onDone();
    } catch (e) {
      setMsg({ ok: false, text: errText(t, e) });
    } finally {
      setBusy(false);
    }
  }

  async function revokeLink() {
    setBusy(true);
    setMsg(null);
    try {
      await apiJson.post(`/v1/stock/${stockId}/revoke`, { lead_id: leadId });
      setMsg({ ok: true, text: t("revoked") });
      onDone();
    } catch (e) {
      setMsg({ ok: false, text: errText(t, e) });
    } finally {
      setBusy(false);
    }
  }

  const canRevoke = link != null && link.share_count > 0 && !link.revoked_at;

  return (
    <div className="space-y-1">
      <div className="flex flex-wrap items-center gap-2">
        <Button size="sm" disabled={busy || !canShare} onClick={share} data-testid="share-stock">
          <Send className="h-4 w-4" /> {link?.share_count ? t("shareAgain") : t("share")}
        </Button>
        <Button size="sm" variant={link?.status === "interested" ? "outline" : "ghost"} disabled={busy}
          onClick={() => mark("interested")} aria-label={t("status.interested")} data-testid="mark-interested">
          <ThumbsUp className="h-4 w-4" />
        </Button>
        <Button size="sm" variant={link?.status === "not_interested" ? "outline" : "ghost"} disabled={busy}
          onClick={() => mark("not_interested")} aria-label={t("status.not_interested")}>
          <ThumbsDown className="h-4 w-4" />
        </Button>
        {canRevoke && (
          <Button size="sm" variant="ghost" disabled={busy}
            onClick={revokeLink} aria-label={t("revokeLink")} data-testid="revoke-link">
            <Ban className="h-4 w-4" />
          </Button>
        )}
      </div>
      {shareHint && <p className="text-xs text-muted">{shareHint}</p>}
      {msg && <p className={`text-xs ${msg.ok ? "text-primary" : "text-danger"}`}>{msg.text}</p>}
    </div>
  );
}

// ---------------- stock page: leads that fit this item ----------------

export function StockMatches({ stockId, available }: { stockId: string; available: boolean }) {
  const t = useTranslations("stockMatch");
  const stageT = useTranslations("stage");
  const [rows, setRows] = useState<StockLeadMatch[] | null>(null);

  const load = useCallback(async () => {
    try {
      setRows(await apiJson.get<StockLeadMatch[]>(`/v1/stock/${stockId}/matches`));
    } catch {
      setRows([]);
    }
  }, [stockId]);
  useEffect(() => { load(); }, [load]);

  if (rows === null) return null;
  return (
    <section className="space-y-2" data-testid="stock-matches">
      <h2 className="flex items-center gap-2 text-sm font-semibold uppercase tracking-wide text-muted">
        <Users className="h-4 w-4" /> {t("leadsTitle", { n: rows.length })}
      </h2>
      {rows.length === 0 && (
        <p className="text-sm text-muted">{available ? t("noLeads") : t("notAvailable")}</p>
      )}
      {rows.map((r) => (
        <Card key={r.lead_id} className="space-y-2 p-3" data-testid="match-row">
          <div className="flex items-start justify-between gap-2">
            <div>
              <Link href={`/leads/${r.lead_id}`} className="font-medium hover:underline">{r.customer_name}</Link>
              <p className="text-xs text-muted">
                {[
                  stageT(r.stage),
                  r.hp_wanted && `${r.hp_wanted} HP`,
                  r.budget_max && t("upTo", { amount: fmtInr(r.budget_max) }),
                  // skip when it only repeats the HP it was parsed from ("50 HP")
                  r.model_interest?.trim().toLowerCase() !== `${r.hp_wanted} hp` && r.model_interest,
                ].filter(Boolean).join(" · ")}
              </p>
            </div>
            {r.score && <Badge tone={r.score === "hot" ? "hot" : r.score === "warm" ? "warm" : "dead"}>{r.score}</Badge>}
          </div>
          <Reasons reasons={r.reasons} />
          <LinkState link={r.link} />
          {available && (
            <PairActions
              stockId={stockId} leadId={r.lead_id} link={r.link} onDone={load}
              canShare={!r.opted_out}
              shareHint={r.opted_out ? t("optedOut") : !r.window_open ? t("templateHint") : null}
            />
          )}
        </Card>
      ))}
    </section>
  );
}

// ---------------- lead page: requirement + tractors that fit ----------------

function RequirementSheet({ lead, onClose, onSaved }: { lead: Lead; onClose(): void; onSaved(l: Lead): void }) {
  const t = useTranslations("stockMatch");
  const [hp, setHp] = useState(lead.hp_wanted ? String(lead.hp_wanted) : "");
  const [budget, setBudget] = useState(lead.budget_max ? String(Math.round(Number(lead.budget_max))) : "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const hpN = hp ? Number(hp) : null;
  const valid = (hpN === null || (hpN >= 10 && hpN <= 150)) && (!budget || Number(budget) > 0);

  async function save() {
    setBusy(true);
    setError(null);
    try {
      onSaved(await apiJson.patch<Lead>(`/v1/leads/${lead.id}`, {
        hp_wanted: hpN, budget_max: budget || null,
      }));
    } catch (e) {
      setError(errText(t, e));
      setBusy(false);
    }
  }

  return (
    <Sheet open onOpenChange={(o) => !o && onClose()} title={t("requirement")}>
      <div className="space-y-3">
        <label className="block space-y-1">
          <span className="text-xs text-muted">{t("hpWanted")}</span>
          <Input inputMode="numeric" value={hp} placeholder="45" data-testid="req-hp"
            onChange={(e) => setHp(e.target.value.replace(/\D/g, "").slice(0, 3))} />
        </label>
        <label className="block space-y-1">
          <span className="text-xs text-muted">{t("budget")}</span>
          <Input inputMode="numeric" value={budget} placeholder="450000" data-testid="req-budget"
            onChange={(e) => setBudget(e.target.value.replace(/\D/g, "").slice(0, 10))} />
        </label>
        <p className="text-xs text-muted">{t("requirementHint")}</p>
        {error && <p className="text-sm text-danger">{error}</p>}
        <Button className="w-full" disabled={busy || !valid} onClick={save} data-testid="req-save">{t("save")}</Button>
      </div>
    </Sheet>
  );
}

export function LeadStockFits({ lead, onLeadChange }: { lead: Lead; onLeadChange(l: Lead): void }) {
  const t = useTranslations("stockMatch");
  const [rows, setRows] = useState<LeadStockMatch[] | null>(null);
  const [editing, setEditing] = useState(false);
  const open = lead.stage !== "won" && lead.stage !== "lost";

  const load = useCallback(async () => {
    try {
      setRows(await apiJson.get<LeadStockMatch[]>(`/v1/stock/for-lead/${lead.id}`));
    } catch {
      setRows(null); // service / recovery roles: no stock access, hide the section
    }
  }, [lead.id]);
  useEffect(() => { load(); }, [load, lead.hp_wanted, lead.budget_max, lead.model_interest]);

  if (rows === null) return null;
  const req = [
    lead.hp_wanted && `${lead.hp_wanted} HP`,
    lead.budget_max && t("upTo", { amount: fmtInr(lead.budget_max) }),
  ].filter(Boolean).join(" · ");

  return (
    <section className="mt-5 space-y-2" data-testid="lead-stock-fits">
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-muted">{t("fitsTitle")}</h2>
        <button type="button" onClick={() => setEditing(true)} data-testid="edit-requirement"
          className="flex items-center gap-1 text-xs text-primary hover:underline">
          <Pencil className="h-3 w-3" /> {req || t("addRequirement")}
        </button>
      </div>
      {rows.length === 0 && <p className="text-sm text-muted">{req || lead.model_interest ? t("noStock") : t("needRequirement")}</p>}
      <div className="grid gap-2 sm:grid-cols-2">
        {rows.map((r) => (
          <Card key={r.stock_id} className="space-y-2 p-3" data-testid="fit-row">
            <Link href={`/stock/${r.stock_id}`} className="flex gap-3">
              <div className="h-16 w-20 shrink-0 overflow-hidden rounded-lg bg-black/5">
                {r.cover_url ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img src={mediaUrl(r.cover_url)} alt="" className="h-full w-full object-cover" loading="lazy" />
                ) : (
                  <div className="flex h-full items-center justify-center text-muted"><ImageOff className="h-4 w-4" /></div>
                )}
              </div>
              <div className="min-w-0">
                <p className="font-medium">{r.brand} {r.model}</p>
                <p className="text-xs text-muted">
                  {[r.year, r.hp && `${r.hp} HP`, r.hours != null && `${r.hours} h`].filter(Boolean).join(" · ")}
                </p>
                <p className="font-semibold tabular-nums">{fmtInr(r.asking_price)}</p>
              </div>
            </Link>
            <Reasons reasons={r.reasons} />
            <LinkState link={r.link} />
            {r.status === "available" && open ? (
              <PairActions stockId={r.stock_id} leadId={lead.id} link={r.link} onDone={load} canShare />
            ) : r.status !== "available" ? (
              <p className="text-xs text-muted">{t("itemGone")}</p>
            ) : null}
          </Card>
        ))}
      </div>
      {editing && (
        <RequirementSheet lead={lead} onClose={() => setEditing(false)}
          onSaved={(l) => { setEditing(false); onLeadChange(l); }} />
      )}
    </section>
  );
}
