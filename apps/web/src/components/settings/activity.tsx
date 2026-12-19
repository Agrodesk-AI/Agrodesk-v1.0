"use client";

import { ErrorState, LoadingSkeleton } from "@/components/ui/screen-state";
import { useCallback, useEffect, useState } from "react";
import { useTranslations } from "next-intl";
import { Download } from "lucide-react";
import { apiJson, apiRaw, apiUrl } from "@/lib/api";
import { fmtDateTime } from "@/lib/dates";
import { fmtInr } from "@/lib/money";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Chip } from "@/components/ui/chip";

type Category = "all" | "team" | "money" | "stock" | "settings";
const CATS: Category[] = ["all", "team", "money", "stock", "settings"];
const MONEY = new Set(["asking_price", "purchase_price", "sold_price", "received", "discount", "amount", "balance"]);
const PAGE = 50;

interface AuditRow {
  id: string;
  at: string;
  actor_name: string | null;
  actor_role: string | null;
  action: string;
  entity_type: string;
  entity_label: string | null;
  changes: Record<string, [unknown, unknown]>;
}

function show(field: string, v: unknown): string {
  if (v === null || v === undefined || v === "") return "—";
  if (MONEY.has(field) && (typeof v === "string" || typeof v === "number")) return fmtInr(v);
  if (typeof v === "boolean") return v ? "✓" : "✗";
  if (Array.isArray(v)) return v.join(", ");
  if (typeof v === "object") return "…";
  return String(v);
}

/** Owner-only, append-only activity log: who changed what, with before → after. */
export function ActivitySection() {
  const t = useTranslations("settings.activity");
  const [cat, setCat] = useState<Category>("all");
  const [rows, setRows] = useState<AuditRow[] | null>(null);
  const [more, setMore] = useState(false);
  const [error, setError] = useState(false);

  const load = useCallback(async (before?: string) => {
    setError(false);
    try {
      const q = `/v1/audit?category=${cat}&limit=${PAGE}${before ? `&before=${encodeURIComponent(before)}` : ""}`;
      const page = await apiJson.get<AuditRow[]>(q);
      setRows((prev) => (before && prev ? [...prev, ...page] : page));
      setMore(page.length === PAGE);
    } catch {
      setError(true);
    }
  }, [cat]);
  useEffect(() => { setRows(null); load(); }, [load]);

  const exportCsv = async () => {
    const res = await apiRaw(apiUrl(`/v1/audit/export?category=${cat}`));
    if (!res.ok) return;
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `audit_${cat}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <section className="space-y-3" data-testid="activity">
      <p className="text-sm text-muted">{t("intro")}</p>
      <div className="flex flex-wrap items-center gap-2">
        {CATS.map((c) => <Chip key={c} active={cat === c} onClick={() => setCat(c)}>{t(`cat.${c}`)}</Chip>)}
        <Button variant="outline" size="sm" onClick={exportCsv}>
          <Download className="h-3.5 w-3.5" /> {t("export")}
        </Button>
      </div>
      {error && <ErrorState message={t("loadFailed")} onRetry={() => load()} />}
      {rows === null && !error && <LoadingSkeleton />}
      {rows && rows.length === 0 && <p className="text-sm text-muted">{t("empty")}</p>}
      {rows && rows.length > 0 && (
        <Card className="divide-y divide-border p-0">
          {rows.map((r) => (
            <div key={r.id} className="space-y-0.5 px-3 py-2" data-testid="audit-row">
              <div className="flex items-start justify-between gap-2">
                <p className="text-sm">
                  <span className="font-medium">{r.actor_name ?? t("system")}</span>{" "}
                  {t.has(`action.${r.action.replace(".", "_")}`) ? t(`action.${r.action.replace(".", "_")}`) : r.action}
                  {r.entity_label && <span className="font-medium"> · {r.entity_label}</span>}
                </p>
                <span className="shrink-0 text-xs text-muted">{fmtDateTime(r.at)}</span>
              </div>
              {Object.entries(r.changes).map(([field, [from, to]]) => (
                <p key={field} className="text-xs text-muted">
                  {t.has(`field.${field}`) ? t(`field.${field}`) : field}:{" "}
                  {from !== null && from !== undefined && <><s>{show(field, from)}</s> → </>}
                  <span className="text-text">{show(field, to)}</span>
                </p>
              ))}
            </div>
          ))}
        </Card>
      )}
      {more && rows && (
        <Button variant="outline" className="w-full" onClick={() => load(rows[rows.length - 1].at)}>
          {t("more")}
        </Button>
      )}
    </section>
  );
}
