"use client";

import { WorkspaceTitle } from "@/components/workspace-title";

import { ErrorState, LoadingSkeleton } from "@/components/ui/screen-state";
import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { AlertTriangle, ImageOff, Plus, Upload, Users } from "lucide-react";
import { apiJson, apiFormUpload, ApiError, mediaUrl } from "@/lib/api";
import { authStore, decodePrincipal } from "@/lib/auth";
import { errText } from "@/lib/errors";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Chip } from "@/components/ui/chip";
import { Empty } from "@/components/ui/empty";
import { Input } from "@/components/ui/input";
import { Sheet } from "@/components/ui/sheet";
import { fmtInr } from "@/lib/money";
import type { AgeingBuckets, StockCondition, StockItem, StockKind, StockSummary } from "@/lib/types";

type View = "open" | "sold" | "withdrawn";
type AgedFilter = "all" | keyof AgeingBuckets;
const CONDITIONS: StockCondition[] = ["excellent", "good", "fair", "needs_work"];
const AGED = 90;
const BUCKET_KEYS: (keyof AgeingBuckets)[] = ["fresh", "mid", "old", "critical"];

function specLine(s: Pick<StockItem, "year" | "hours" | "hp">, t: (k: string, v?: Record<string, number>) => string) {
  return [
    s.year && String(s.year),
    s.hours != null && t("hoursShort", { n: s.hours }),
    s.hp && `${s.hp} HP`,
  ]
    .filter(Boolean)
    .join(" · ");
}

function StockCard({ s }: { s: StockItem }) {
  const t = useTranslations("stock");
  const cover = s.photos[0];
  const aged = s.days_in_stock >= AGED && (s.status === "available" || s.status === "reserved");
  return (
    <Link href={`/stock/${s.id}`} data-testid="stock-card">
      <Card className="overflow-hidden p-0 hover:border-primary">
        <div className="relative aspect-[4/3] bg-subtle">
          {cover ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img src={mediaUrl(cover.url)} alt="" className="h-full w-full object-cover" loading="lazy" />
          ) : (
            <div className="flex h-full items-center justify-center text-muted">
              <ImageOff className="h-6 w-6" />
            </div>
          )}
          {s.status === "available" && !!s.match_count && (
            <Badge tone="hot" className="absolute right-2 top-2" data-testid="match-count">
              <Users className="mr-1 inline h-3 w-3" />{t("leadsFit", { n: s.match_count })}
            </Badge>
          )}
          {s.status !== "available" && (
            <Badge tone={s.status === "reserved" ? "warm" : "dead"} className="absolute left-2 top-2">
              {t(`status.${s.status}`)}
            </Badge>
          )}
        </div>
        <div className="space-y-1 p-3">
          <p className="font-medium">{s.brand} {s.model}</p>
          <p className="text-xs text-muted">{specLine(s, t) || t(`kind.${s.kind}`)}</p>
          <div className="flex items-center justify-between">
            <span className="font-semibold tabular-nums">{fmtInr(s.sold_price ?? s.asking_price)}</span>
            <span className={`flex items-center gap-1 text-xs ${aged ? "font-medium text-danger" : "text-muted"}`}>
              {aged && <AlertTriangle className="h-3 w-3" aria-hidden />}
              {t("days", { n: s.days_in_stock })}
            </span>
          </div>
        </div>
      </Card>
    </Link>
  );
}

function AddSheet({ onClose }: { onClose(): void }) {
  const t = useTranslations("stock");
  const router = useRouter();
  const isOwner = decodePrincipal(authStore.access)?.role === "owner";
  const [kind, setKind] = useState<StockKind>("tractor");
  const [brand, setBrand] = useState("");
  const [model, setModel] = useState("");
  const [year, setYear] = useState("");
  const [hours, setHours] = useState("");
  const [hp, setHp] = useState("");
  const [reg, setReg] = useState("");
  const [condition, setCondition] = useState<StockCondition>("good");
  const [asking, setAsking] = useState("");
  const [bought, setBought] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const num = (v: string) => (v ? Number(v) : null);
  const digits = (v: string) => v.replace(/\D/g, "");

  async function submit() {
    setBusy(true);
    setError(null);
    try {
      const s = await apiJson.post<StockItem>("/v1/stock", {
        kind, brand, model, year: num(year), hours: num(hours), hp: num(hp),
        registration_no: reg || null, condition, asking_price: asking,
        purchase_price: isOwner && bought ? bought : null,
      });
      router.push(`/stock/${s.id}`);
    } catch (e) {
      setError(errText(t, e));
      setBusy(false);
    }
  }

  return (
    <Sheet open onOpenChange={(o) => !o && onClose()} title={t("add")}>
      <div className="max-h-[70dvh] space-y-3 overflow-y-auto pb-1">
        <div className="flex gap-2">
          {(["tractor", "implement"] as StockKind[]).map((k) => (
            <Chip key={k} active={kind === k} onClick={() => setKind(k)}>{t(`kind.${k}`)}</Chip>
          ))}
        </div>
        <div className="grid grid-cols-2 gap-2">
          <Input placeholder={t("brand")} value={brand} onChange={(e) => setBrand(e.target.value)} data-testid="stock-brand" />
          <Input placeholder={t("model")} value={model} onChange={(e) => setModel(e.target.value)} data-testid="stock-model" />
        </div>
        <div className="grid grid-cols-3 gap-2">
          <Input inputMode="numeric" placeholder={t("year")} value={year} onChange={(e) => setYear(digits(e.target.value).slice(0, 4))} />
          <Input inputMode="numeric" placeholder={t("hours")} value={hours} onChange={(e) => setHours(digits(e.target.value))} />
          <Input inputMode="numeric" placeholder="HP" value={hp} onChange={(e) => setHp(digits(e.target.value).slice(0, 3))} />
        </div>
        <Input placeholder={t("regNo")} value={reg} onChange={(e) => setReg(e.target.value)} />
        <div className="flex flex-wrap gap-2">
          {CONDITIONS.map((c) => (
            <Chip key={c} active={condition === c} onClick={() => setCondition(c)}>{t(`condition.${c}`)}</Chip>
          ))}
        </div>
        <div className="grid grid-cols-2 gap-2">
          <Input inputMode="decimal" placeholder={t("asking")} value={asking}
            onChange={(e) => setAsking(e.target.value.replace(/[^\d.]/g, ""))} data-testid="stock-asking" />
          {isOwner && (
            <Input inputMode="decimal" placeholder={t("purchase")} value={bought}
              onChange={(e) => setBought(e.target.value.replace(/[^\d.]/g, ""))} />
          )}
        </div>
        {isOwner && <p className="text-xs text-muted">{t("purchaseNote")}</p>}
        {error && <p className="text-sm text-danger">{error}</p>}
        <Button className="w-full" size="lg" disabled={busy || !brand.trim() || !model.trim() || !(Number(asking) > 0)}
          onClick={submit} data-testid="stock-submit">
          {t("addAndPhotos")}
        </Button>
      </div>
    </Sheet>
  );
}

interface ImportResult { created: number; errors: { row: number; error: string }[] }

export default function StockPage() {
  const t = useTranslations("stock");
  const isOwner = decodePrincipal(authStore.access)?.role === "owner";
  const [view, setView] = useState<View>("open");
  const [aged, setAged] = useState<AgedFilter>("all");
  const [items, setItems] = useState<StockItem[] | null>(null);
  const [summary, setSummary] = useState<StockSummary | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);
  const [importMsg, setImportMsg] = useState<string | null>(null);
  const csvRef = useRef<HTMLInputElement>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const qs = aged !== "all" ? `&aged=${aged}` : "";
      const [s, list] = await Promise.all([
        apiJson.get<StockSummary>("/v1/stock/summary"),
        apiJson.get<StockItem[]>(`/v1/stock?view=${view}${qs}`),
      ]);
      setSummary(s);
      setItems(list);
    } catch (e) {
      setError(e instanceof ApiError && e.status === 403 ? t("noAccess") : t("loadFailed"));
    }
  }, [view, aged, t]);
  useEffect(() => {
    setItems(null);
    load();
  }, [load]);

  async function importCsv(file: File) {
    setImportMsg(null);
    try {
      const fd = new FormData();
      fd.append("file", file);
      const r = await apiFormUpload<ImportResult>("/v1/stock/import", fd);
      const msg = t("importDone", { n: r.created, e: r.errors.length });
      setImportMsg(msg);
      await load();
    } catch (e) {
      setImportMsg(e instanceof ApiError ? errText(t, e) : t("loadFailed"));
    } finally {
      if (csvRef.current) csvRef.current.value = "";
    }
  }

  if (error) return <ErrorState message={error} onRetry={load} />;

  return (
    <div className="space-y-4 pb-4">
      <header className="flex flex-wrap items-center justify-between gap-3 rounded-3xl border border-border-button-default bg-background-primary-default p-4">
        <WorkspaceTitle assistant="kabir">{t("title")}</WorkspaceTitle>
        <div className="flex items-center gap-2">
          {isOwner && (
            <>
              <input ref={csvRef} type="file" accept=".csv" className="hidden"
                onChange={(e) => { const f = e.target.files?.[0]; if (f) importCsv(f); }} />
              <Button size="sm" variant="outline" onClick={() => csvRef.current?.click()} data-testid="import-stock">
                <Upload className="h-4 w-4" /> {t("import")}
              </Button>
            </>
          )}
          <Button size="sm" onClick={() => setAdding(true)} data-testid="add-stock">
            <Plus className="h-4 w-4" /> {t("add")}
          </Button>
        </div>
      </header>

      {summary && (
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4" data-testid="stock-summary">
          {[
            [t("available"), String(summary.available)],
            [t("reserved"), String(summary.reserved)],
            [t("stockValue"), fmtInr(summary.stock_value)],
            [t("soldMonth"), `${summary.sold_this_month} · ${fmtInr(summary.sold_value_this_month)}`],
          ].map(([label, value]) => (
            <Card key={label} className="space-y-1 p-3">
              <p className="text-xs text-muted">{label}</p>
              <p className="text-lg font-semibold tabular-nums">{value}</p>
            </Card>
          ))}
        </div>
      )}
      {importMsg && (
        <p className="rounded-xl bg-primary/10 p-2 text-sm text-primary">{importMsg}</p>
      )}
      {summary && summary.aged_90 > 0 && (
        <p className="flex items-center gap-2 rounded-xl bg-danger/10 p-2 text-sm text-danger">
          <AlertTriangle className="h-4 w-4" /> {t("agedWarn", { n: summary.aged_90 })}
        </p>
      )}

      <div className="flex gap-2">
        {(["open", "sold", "withdrawn"] as View[]).map((v) => (
          <Chip key={v} active={view === v} onClick={() => { setView(v); setAged("all"); }}>{t(`view.${v}`)}</Chip>
        ))}
      </div>

      {/* Ageing bucket filter — only for open stock */}
      {view === "open" && summary && (
        <div className="flex flex-wrap gap-2" role="group" aria-label={t("ageing")}>
          <Chip active={aged === "all"} onClick={() => setAged("all")}>{t("ageAll")}</Chip>
          {BUCKET_KEYS.map((k) => (
            <Chip key={k} active={aged === k} onClick={() => setAged(k)}>
              {t(`age_${k}`, { n: summary.ageing[k] })}
            </Chip>
          ))}
        </div>
      )}

      {items === null && <LoadingSkeleton />}
      {items && items.length === 0 && <Empty title={t("empty")} body={t("emptyBody")} />}
      {items && items.length > 0 && (
        <div className="grid grid-cols-2 gap-3 md:grid-cols-3">
          {items.map((s) => <StockCard key={s.id} s={s} />)}
        </div>
      )}
      {adding && <AddSheet onClose={() => setAdding(false)} />}
    </div>
  );
}
