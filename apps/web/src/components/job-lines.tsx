"use client";

import { useEffect, useState } from "react";
import { useTranslations } from "next-intl";
import { Pencil, Plus, Trash2 } from "lucide-react";
import { apiJson } from "@/lib/api";
import { errText } from "@/lib/errors";
import { fmtInr } from "@/lib/money";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Chip } from "@/components/ui/chip";
import { Input } from "@/components/ui/input";
import { Sheet } from "@/components/ui/sheet";
import type { JobLine, JobLineKind, PartSuggest, ServiceJob } from "@/lib/types";

const KINDS: JobLineKind[] = ["part", "labour", "other"];
const num = (v: string) => v.replace(/[^\d.]/g, "");
const qtyText = (q: string) => String(Number(q));

function LineSheet({
  job, line, onDone, onCancel,
}: { job: ServiceJob; line: JobLine | null; onDone(j: ServiceJob): void; onCancel(): void }) {
  const t = useTranslations("jobCard");
  const [kind, setKind] = useState<JobLineKind>(line?.kind ?? "part");
  const [desc, setDesc] = useState(line?.description ?? "");
  const [partNo, setPartNo] = useState(line?.part_no ?? "");
  const [qty, setQty] = useState(line ? qtyText(line.qty) : "1");
  const [price, setPrice] = useState(line ? String(Number(line.unit_price)) : "");
  const [hints, setHints] = useState<PartSuggest[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Suggestions from this workshop's own past job cards (debounced).
  useEffect(() => {
    if (line) return;
    const id = window.setTimeout(() => {
      apiJson.get<PartSuggest[]>(`/v1/service/jobs/parts?q=${encodeURIComponent(desc.trim())}`)
        .then((r) => setHints(r.filter((h) => h.description.toLowerCase() !== desc.trim().toLowerCase())))
        .catch(() => setHints([]));
    }, 250);
    return () => window.clearTimeout(id);
  }, [desc, line]);

  const amount = Number(qty || 0) * Number(price || 0);
  const valid = desc.trim() && Number(qty) > 0 && price !== "" && Number(price) >= 0;

  async function save() {
    setBusy(true);
    setError(null);
    const body = { kind, description: desc.trim(), part_no: partNo.trim() || null, qty, unit_price: price };
    try {
      onDone(line
        ? await apiJson.patch<ServiceJob>(`/v1/service/jobs/${job.id}/lines/${line.id}`, body)
        : await apiJson.post<ServiceJob>(`/v1/service/jobs/${job.id}/lines`, body));
    } catch (e) {
      setError(errText(t, e));
      setBusy(false);
    }
  }

  return (
    <Sheet open onOpenChange={(o) => !o && onCancel()} title={line ? t("editLine") : t("addLine")}>
      <div className="space-y-3">
        <div className="flex gap-2">
          {KINDS.map((k) => <Chip key={k} active={kind === k} onClick={() => setKind(k)}>{t(`kind.${k}`)}</Chip>)}
        </div>
        <Input placeholder={t(kind === "labour" ? "labourPlaceholder" : "descPlaceholder")} value={desc}
          onChange={(e) => setDesc(e.target.value.slice(0, 200))} data-testid="line-desc" autoFocus />
        {hints.length > 0 && (
          <div className="flex flex-wrap gap-1.5" data-testid="line-hints">
            {hints.slice(0, 6).map((h) => (
              <button key={`${h.kind}-${h.description}`} type="button"
                className="rounded-full border border-border px-2.5 py-1 text-xs hover:border-primary"
                onClick={() => {
                  setKind(h.kind); setDesc(h.description); setPartNo(h.part_no ?? "");
                  setPrice(String(Number(h.unit_price))); setHints([]);
                }}>
                {h.description} · {fmtInr(h.unit_price)}
              </button>
            ))}
          </div>
        )}
        {kind === "part" && (
          <Input placeholder={t("partNo")} value={partNo} onChange={(e) => setPartNo(e.target.value.slice(0, 50))} />
        )}
        <div className="grid grid-cols-2 gap-2">
          <label className="space-y-1">
            <span className="text-xs text-muted">{t(kind === "labour" ? "hoursQty" : "qty")}</span>
            <Input inputMode="decimal" value={qty} onChange={(e) => setQty(num(e.target.value))} data-testid="line-qty" />
          </label>
          <label className="space-y-1">
            <span className="text-xs text-muted">{t(kind === "labour" ? "rate" : "unitPrice")}</span>
            <Input inputMode="decimal" value={price} onChange={(e) => setPrice(num(e.target.value))} data-testid="line-price" />
          </label>
        </div>
        <p className="text-right text-sm">{t("lineAmount")}: <span className="font-semibold tabular-nums">{fmtInr(amount)}</span></p>
        {error && <p className="text-sm text-danger">{error}</p>}
        <Button className="w-full" disabled={busy || !valid} onClick={save} data-testid="line-save">{t("save")}</Button>
      </div>
    </Sheet>
  );
}

function DiscountSheet({ job, onDone, onCancel }: { job: ServiceJob; onDone(j: ServiceJob): void; onCancel(): void }) {
  const t = useTranslations("jobCard");
  const [v, setV] = useState(job.discount_amount && Number(job.discount_amount) ? String(Number(job.discount_amount)) : "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  async function save() {
    setBusy(true);
    setError(null);
    try {
      onDone(await apiJson.patch<ServiceJob>(`/v1/service/jobs/${job.id}`, { discount_amount: v || "0" }));
    } catch (e) {
      setError(errText(t, e));
      setBusy(false);
    }
  }
  return (
    <Sheet open onOpenChange={(o) => !o && onCancel()} title={t("discount")}>
      <div className="space-y-3">
        <Input inputMode="decimal" value={v} placeholder="0" onChange={(e) => setV(num(e.target.value))}
          data-testid="discount-input" autoFocus />
        {error && <p className="text-sm text-danger">{error}</p>}
        <Button className="w-full" disabled={busy} onClick={save}>{t("save")}</Button>
      </div>
    </Sheet>
  );
}

/** Parts & labour on a job card. Editable while the job is open / in progress / ready. */
export function JobLines({ job, editable, onChange }: { job: ServiceJob; editable: boolean; onChange(j: ServiceJob): void }) {
  const t = useTranslations("jobCard");
  const [sheet, setSheet] = useState<"add" | "discount" | JobLine | null>(null);
  const [error, setError] = useState<string | null>(null);
  const lines = job.lines ?? [];
  const tot = job.totals;

  async function remove(ln: JobLine) {
    setError(null);
    try {
      onChange(await apiJson.del<ServiceJob>(`/v1/service/jobs/${job.id}/lines/${ln.id}`));
    } catch (e) {
      setError(errText(t, e));
    }
  }
  const done = (j: ServiceJob) => { setSheet(null); onChange(j); };

  if (!editable && lines.length === 0) return null;
  return (
    <section className="space-y-2" data-testid="job-lines">
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-muted">{t("title")}</h2>
        {editable && (
          <Button size="sm" variant="outline" onClick={() => setSheet("add")} data-testid="add-line">
            <Plus className="h-4 w-4" /> {t("addLine")}
          </Button>
        )}
      </div>
      {lines.length === 0 ? (
        <p className="text-sm text-muted">{t("empty")}</p>
      ) : (
        <Card className="divide-y divide-border p-0">
          {lines.map((ln) => (
            <div key={ln.id} className="flex items-start gap-2 px-3 py-2" data-testid="job-line">
              <div className="min-w-0 flex-1">
                <p className="text-sm font-medium">
                  {ln.description}
                  {ln.part_no && <span className="ml-1 text-xs text-muted">({ln.part_no})</span>}
                </p>
                <p className="text-xs text-muted">
                  <Badge className="mr-1 align-middle">{t(`kind.${ln.kind}`)}</Badge>
                  {qtyText(ln.qty)} × {fmtInr(ln.unit_price)}
                </p>
              </div>
              <span className="pt-0.5 text-sm font-semibold tabular-nums">{fmtInr(ln.amount)}</span>
              {editable && (
                <div className="flex">
                  <button type="button" className="p-1 text-muted hover:text-text" aria-label={t("editLine")}
                    onClick={() => setSheet(ln)}><Pencil className="h-4 w-4" /></button>
                  <button type="button" className="p-1 text-muted hover:text-danger" aria-label={t("remove")}
                    onClick={() => remove(ln)}><Trash2 className="h-4 w-4" /></button>
                </div>
              )}
            </div>
          ))}
          {tot && (
            <div className="space-y-1 bg-black/[.03] px-3 py-2 text-sm" data-testid="job-totals">
              {[["part", tot.parts], ["labour", tot.labour], ["other", tot.other]]
                .filter(([, v]) => Number(v) > 0)
                .map(([k, v]) => (
                  <p key={k} className="flex justify-between text-muted"><span>{t(`kind.${k}`)}</span><span className="tabular-nums">{fmtInr(v)}</span></p>
                ))}
              <p className="flex justify-between">
                {editable ? (
                  <button type="button" className="text-primary hover:underline" onClick={() => setSheet("discount")}
                    data-testid="edit-discount">{t("discount")}</button>
                ) : <span>{t("discount")}</span>}
                <span className="tabular-nums">− {fmtInr(tot.discount)}</span>
              </p>
              <p className="flex justify-between text-base font-semibold"><span>{t("total")}</span><span className="tabular-nums">{fmtInr(tot.total)}</span></p>
            </div>
          )}
        </Card>
      )}
      {error && <p className="text-sm text-danger">{error}</p>}
      {(sheet === "add" || (sheet && typeof sheet === "object")) && (
        <LineSheet job={job} line={sheet === "add" ? null : sheet} onDone={done} onCancel={() => setSheet(null)} />
      )}
      {sheet === "discount" && <DiscountSheet job={job} onDone={done} onCancel={() => setSheet(null)} />}
    </section>
  );
}
