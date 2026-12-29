"use client";

import { WorkspaceTitle } from "@/components/workspace-title";

import { ErrorState, LoadingSkeleton } from "@/components/ui/screen-state";
import { useCallback, useEffect, useState } from "react";
import { useTranslations } from "next-intl";
import { AlertTriangle, Plus } from "lucide-react";
import { apiJson, ApiError } from "@/lib/api";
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
import type { PartItem, PartListResponse } from "@/lib/types";

export default function PartsPage() {
  const t = useTranslations("parts");
  const [loadFailed, setLoadFailed] = useState(false);
  const [data, setData] = useState<PartListResponse | null>(null);
  const [q, setQ] = useState("");
  const [lowOnly, setLowOnly] = useState(false);
  const [sheet, setSheet] = useState<"add" | "edit" | "restock" | null>(null);
  const [editing, setEditing] = useState<PartItem | null>(null);
  const [err, setErr] = useState("");
  const isOwner = decodePrincipal(authStore.access)?.role === "owner";

  const load = useCallback(async () => {
    setLoadFailed(false);
    const params = new URLSearchParams();
    if (q) params.set("q", q);
    if (lowOnly) params.set("low_stock", "true");
    const qs = params.toString();
    try {
      setData(await apiJson.get<PartListResponse>(`/v1/parts${qs ? `?${qs}` : ""}`));
    } catch {
      setLoadFailed(true);
    }
  }, [q, lowOnly]);

  useEffect(() => { load(); }, [load]);

  const items = data?.items ?? [];

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <WorkspaceTitle assistant="neel">{t("title")}</WorkspaceTitle>
        <Button size="sm" onClick={() => { setEditing(null); setSheet("add"); }}>
          <Plus className="h-4 w-4" /> {t("add")}
        </Button>
      </div>

      <div className="flex gap-2">
        <Input
          placeholder={t("search")}
          value={q}
          onChange={(e) => setQ(e.target.value)}
          className="max-w-xs"
        />
        <Chip active={lowOnly} onClick={() => setLowOnly(!lowOnly)}>
          <AlertTriangle className="h-3.5 w-3.5" />
          {t("lowStock")}
          {data && data.low_stock_count > 0 && (
            <Badge tone="hot" className="ml-1">{data.low_stock_count}</Badge>
          )}
        </Chip>
      </div>

      {loadFailed ? <ErrorState onRetry={load} /> : !data && <LoadingSkeleton />}
      {items.length === 0 && data && !loadFailed && <Empty title={t("empty")} />}

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {items.map((p) => (
          <Card
            key={p.id}
            className="cursor-pointer p-4 hover:border-primary"
            onClick={() => { setEditing(p); setSheet("edit"); }}
          >
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <p className="font-medium">{p.description}</p>
                <p className="text-xs text-muted">{p.part_no}</p>
              </div>
              {p.low_stock && (
                <Badge tone="hot" className="shrink-0">
                  <AlertTriangle className="mr-1 inline h-3 w-3" />{t("low")}
                </Badge>
              )}
            </div>
            <div className="mt-2 flex items-baseline justify-between text-sm">
              <span>{t("qty")}: <strong className="tabular-nums">{Number(p.qty_on_hand)}</strong></span>
              <span className="tabular-nums">{fmtInr(p.unit_price)}</span>
            </div>
          </Card>
        ))}
      </div>

      {sheet === "add" && (
        <PartFormSheet
          t={t}
          isOwner={isOwner}
          onClose={() => setSheet(null)}
          onSaved={() => { setSheet(null); load(); }}
        />
      )}
      {sheet === "edit" && editing && (
        <PartFormSheet
          t={t}
          isOwner={isOwner}
          part={editing}
          onClose={() => setSheet(null)}
          onSaved={() => { setSheet(null); load(); }}
          onRestock={() => setSheet("restock")}
        />
      )}
      {sheet === "restock" && editing && (
        <RestockSheet
          t={t}
          part={editing}
          onClose={() => setSheet(null)}
          onSaved={() => { setSheet(null); load(); }}
        />
      )}
      {err && <p className="text-sm text-danger">{err}</p>}
    </div>
  );
}

function PartFormSheet({
  t, isOwner, part, onClose, onSaved, onRestock,
}: {
  t: (k: string) => string;
  isOwner: boolean;
  part?: PartItem;
  onClose: () => void;
  onSaved: () => void;
  onRestock?: () => void;
}) {
  const tt = useTranslations("parts");
  const [partNo, setPartNo] = useState(part?.part_no ?? "");
  const [desc, setDesc] = useState(part?.description ?? "");
  const [price, setPrice] = useState(part?.unit_price ?? "");
  const [costPrice, setCostPrice] = useState(part?.cost_price ?? "");
  const [qty, setQty] = useState(part?.qty_on_hand ?? "0");
  const [minQty, setMinQty] = useState(part?.min_qty ?? "0");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  const save = async () => {
    setBusy(true);
    setErr("");
    try {
      if (part) {
        await apiJson.patch(`/v1/parts/${part.id}`, {
          part_no: partNo || undefined,
          description: desc || undefined,
          unit_price: price ? Number(price) : undefined,
          cost_price: isOwner && costPrice ? Number(costPrice) : undefined,
          min_qty: Number(minQty),
        });
      } else {
        await apiJson.post("/v1/parts", {
          part_no: partNo,
          description: desc,
          unit_price: Number(price),
          cost_price: isOwner && costPrice ? Number(costPrice) : undefined,
          qty_on_hand: Number(qty),
          min_qty: Number(minQty),
        });
      }
      onSaved();
    } catch (e) {
      setErr(e instanceof ApiError ? errText(tt, e) : String(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Sheet open onOpenChange={(o) => !o && onClose()} title={part ? tt("editPart") : tt("addPart")}>
      <div className="space-y-3">
        <Input placeholder={tt("partNo")} value={partNo} onChange={(e) => setPartNo(e.target.value)} />
        <Input placeholder={tt("description")} value={desc} onChange={(e) => setDesc(e.target.value)} />
        <Input placeholder={tt("unitPrice")} type="number" value={price} onChange={(e) => setPrice(e.target.value)} />
        {isOwner && (
          <Input placeholder={tt("costPrice")} type="number" value={costPrice} onChange={(e) => setCostPrice(e.target.value)} />
        )}
        {!part && (
          <Input placeholder={tt("qtyOnHand")} type="number" value={qty} onChange={(e) => setQty(e.target.value)} />
        )}
        <Input placeholder={tt("minQty")} type="number" value={minQty} onChange={(e) => setMinQty(e.target.value)} />
        {err && <p className="text-sm text-danger">{err}</p>}
        <div className="flex gap-2">
          <Button onClick={save} disabled={busy || !partNo || !desc || !price} className="flex-1">
            {part ? tt("save") : tt("add")}
          </Button>
          {part && onRestock && (
            <Button variant="outline" onClick={onRestock}>
              {tt("restock")}
            </Button>
          )}
        </div>
      </div>
    </Sheet>
  );
}

function RestockSheet({
  t, part, onClose, onSaved,
}: {
  t: (k: string) => string;
  part: PartItem;
  onClose: () => void;
  onSaved: () => void;
}) {
  const tt = useTranslations("parts");
  const [qty, setQty] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  const save = async () => {
    setBusy(true);
    setErr("");
    try {
      await apiJson.post(`/v1/parts/${part.id}/restock`, { qty: Number(qty) });
      onSaved();
    } catch (e) {
      setErr(e instanceof ApiError ? errText(tt, e) : String(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Sheet open onOpenChange={(o) => !o && onClose()} title={tt("restockTitle")}>
      <div className="space-y-3">
        <p className="text-sm">{part.description} ({part.part_no})</p>
        <p className="text-sm text-muted">{tt("currentQty")}: {Number(part.qty_on_hand)}</p>
        <Input placeholder={tt("addQty")} type="number" value={qty} onChange={(e) => setQty(e.target.value)} autoFocus />
        {err && <p className="text-sm text-danger">{err}</p>}
        <Button onClick={save} disabled={busy || !qty || Number(qty) <= 0} className="w-full">
          {tt("restock")}
        </Button>
      </div>
    </Sheet>
  );
}
