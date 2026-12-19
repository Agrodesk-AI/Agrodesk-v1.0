"use client";

import { ErrorState, LoadingSkeleton } from "@/components/ui/screen-state";
import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useTranslations } from "next-intl";
import { AlertTriangle, ArrowLeft, Camera, History, StickyNote, Star, Trash2 } from "lucide-react";
import { apiJson, apiMediaUpload, mediaUrl } from "@/lib/api";
import { authStore, decodePrincipal } from "@/lib/auth";
import { errText } from "@/lib/errors";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { StockMatches } from "@/components/stock-matches";
import { Sheet } from "@/components/ui/sheet";
import { fmtDateTime, fmtPhone } from "@/lib/dates";
import { addDaysIso, fmtDay, fmtInr, todayIst } from "@/lib/money";
import type { StockItem } from "@/lib/types";

const MAX_PHOTOS = 8;

interface PriceChange {
  old_price: number;
  new_price: number;
  changed_by: string | null;
  at: string;
}

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex justify-between gap-3 py-1 text-sm">
      <span className="text-muted">{label}</span>
      <span className="text-right">{children}</span>
    </div>
  );
}

/** Inline-editable internal remarks card. */
function RemarksCard({
  stockId, initial, editable, onSaved,
}: { stockId: string; initial: string | null; editable: boolean; onSaved: (v: string | null) => void }) {
  const t = useTranslations("stock");
  const [text, setText] = useState(initial ?? "");
  const [saving, setSaving] = useState(false);

  async function save() {
    const val = text.trim() || null;
    if (val === initial) return;
    setSaving(true);
    try {
      await apiJson.patch(`/v1/stock/${stockId}`, { remarks: val });
      onSaved(val);
    } catch { /* best-effort */ }
    setSaving(false);
  }

  return (
    <Card className="space-y-2 p-3">
      <h2 className="flex items-center gap-2 text-sm font-semibold">
        <StickyNote className="h-4 w-4" /> {t("remarks")}
      </h2>
      {editable ? (
        <textarea
          className="w-full resize-none rounded-lg border border-border bg-surface p-2 text-sm focus:border-primary focus:outline-none"
          rows={3}
          placeholder={t("remarksPlaceholder")}
          value={text}
          onChange={(e) => setText(e.target.value)}
          onBlur={save}
          disabled={saving}
          maxLength={2000}
        />
      ) : (
        <p className="text-sm text-muted">{initial || t("noRemarks")}</p>
      )}
    </Card>
  );
}

type SheetKind = "reserve" | "sell" | "withdraw" | "price" | null;

export default function StockDetail() {
  const t = useTranslations("stock");
  const common = useTranslations("common");
  const { id } = useParams<{ id: string }>();
  const isOwner = decodePrincipal(authStore.access)?.role === "owner";
  const [s, setS] = useState<StockItem | null>(null);
  const [active, setActive] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [uploading, setUploading] = useState(0);
  const [sheet, setSheet] = useState<SheetKind>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const [priceHistory, setPriceHistory] = useState<PriceChange[]>([]);
  // sheet fields
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [until, setUntil] = useState(addDaysIso(todayIst(), 7));
  const [price, setPrice] = useState("");
  const [received, setReceived] = useState("");
  const [balanceOn, setBalanceOn] = useState(addDaysIso(todayIst(), 30));
  const [reason, setReason] = useState("");

  const load = useCallback(async () => {
    setError(null);
    try {
      setS(await apiJson.get<StockItem>(`/v1/stock/${id}`));
    } catch (e) {
      setError(errText(t, e, "loadFailed"));
    }
    if (isOwner) {
      try {
        setPriceHistory(await apiJson.get<PriceChange[]>(`/v1/stock/${id}/price-history`));
      } catch {
        /* non-critical */
      }
    }
  }, [id, t, isOwner]);
  useEffect(() => {
    load();
  }, [load]);

  async function act(path: string, body: unknown) {
    setBusy(true);
    setError(null);
    try {
      setS(await apiJson.post<StockItem>(`/v1/stock/${id}/${path}`, body));
      setSheet(null);
    } catch (e) {
      setError(errText(t, e));
    } finally {
      setBusy(false);
    }
  }

  async function upload(files: FileList | null) {
    if (!files || !s) return;
    const room = MAX_PHOTOS - s.photos.length;
    const list = Array.from(files).slice(0, room);
    setError(null);
    for (let i = 0; i < list.length; i++) {
      setUploading(list.length - i);
      try {
        setS(await apiMediaUpload<StockItem>(`/v1/stock/${id}/photos`, list[i]));
      } catch (e) {
        setError(errText(t, e));
        break;
      }
    }
    setUploading(0);
    if (fileRef.current) fileRef.current.value = "";
  }

  async function photoAction(photoId: string, kind: "cover" | "delete") {
    setBusy(true);
    try {
      setS(
        kind === "cover"
          ? await apiJson.post<StockItem>(`/v1/stock/${id}/photos/${photoId}/cover`, {})
          : await apiJson.del<StockItem>(`/v1/stock/${id}/photos/${photoId}`),
      );
      setActive(0);
    } catch (e) {
      setError(errText(t, e));
    } finally {
      setBusy(false);
    }
  }

  function open(kind: SheetKind) {
    if (!s) return;
    setName(kind === "sell" ? (s.reserved_customer_name ?? "") : "");
    setPhone(kind === "sell" ? (s.reserved_customer_phone ?? "") : "");
    setPrice(String(Number(s.asking_price)));
    setReceived("");
    setReason("");
    setError(null);
    setSheet(kind);
  }

  if (error && !s) return <ErrorState message={error} onRetry={load} />;
  if (!s) return <LoadingSkeleton />;
  const editable = s.status !== "sold";
  const photo = s.photos[Math.min(active, s.photos.length - 1)];
  const margin =
    isOwner && s.purchase_price ? Number(s.sold_price ?? s.asking_price) - Number(s.purchase_price) : null;
  const customerOk = name.trim() && phone.replace(/\D/g, "").length >= 10;
  const balance = Math.max(0, Number(price || 0) - Number(received || 0));

  return (
    <div className="space-y-4 pb-4">
      <Link href="/stock" className="inline-flex items-center gap-1 text-sm text-muted">
        <ArrowLeft className="h-4 w-4" /> {t("title")}
      </Link>

      <Card className="space-y-2 p-2">
        <div className="relative aspect-[4/3] overflow-hidden rounded-xl bg-subtle">
          {photo ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img src={mediaUrl(photo.url)} alt="" className="h-full w-full object-contain" data-testid="main-photo" />
          ) : (
            <div className="flex h-full flex-col items-center justify-center gap-2 text-sm text-muted">
              <Camera className="h-8 w-8" /> {t("noPhotos")}
            </div>
          )}
          {photo && editable && (
            <div className="absolute right-2 top-2 flex gap-1">
              {active > 0 && (
                <Button size="sm" variant="secondary" disabled={busy} onClick={() => photoAction(photo.id, "cover")}>
                  <Star className="h-4 w-4" /> {t("makeCover")}
                </Button>
              )}
              <Button size="sm" variant="secondary" disabled={busy} aria-label={t("deletePhoto")}
                onClick={() => photoAction(photo.id, "delete")}>
                <Trash2 className="h-4 w-4" />
              </Button>
            </div>
          )}
        </div>
        <div className="flex gap-2 overflow-x-auto">
          {s.photos.map((p, i) => (
            <button key={p.id} type="button" onClick={() => setActive(i)}
              className={`h-14 w-20 shrink-0 overflow-hidden rounded-lg border-2 ${i === active ? "border-primary" : "border-transparent"}`}>
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={mediaUrl(p.url)} alt="" className="h-full w-full object-cover" />
            </button>
          ))}
          {editable && s.photos.length < MAX_PHOTOS && (
            <button type="button" onClick={() => fileRef.current?.click()} disabled={uploading > 0}
              className="flex h-14 w-20 shrink-0 flex-col items-center justify-center rounded-lg border border-dashed border-border text-xs text-muted"
              data-testid="add-photo">
              <Camera className="h-4 w-4" />
              {uploading ? t("uploading", { n: uploading }) : t("addPhoto")}
            </button>
          )}
          <input ref={fileRef} type="file" accept="image/jpeg,image/png,image/webp" multiple hidden
            onChange={(e) => upload(e.target.files)} data-testid="photo-input" />
        </div>
        <p className="px-1 text-xs text-muted">{t("photoNote", { n: MAX_PHOTOS })}</p>
      </Card>

      <header className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs text-muted">{t(`kind.${s.kind}`)} · {t(`condition.${s.condition}`)}</p>
          <h1 className="text-xl font-semibold">{s.brand} {s.model}</h1>
          {s.registration_no && <p className="text-sm text-muted">{s.registration_no}</p>}
        </div>
        <div className="text-right">
          <p className="text-2xl font-semibold tabular-nums">{fmtInr(s.sold_price ?? s.asking_price)}</p>
          <Badge tone={s.status === "available" ? "primary" : s.status === "reserved" ? "warm" : "dead"}
            data-testid="stock-status">
            {t(`status.${s.status}`)}
          </Badge>
        </div>
      </header>

      <Card className="divide-y divide-border">
        <Row label={t("year")}>{s.year ?? "—"}</Row>
        <Row label={t("hours")}>{s.hours ?? "—"}</Row>
        <Row label="HP">{s.hp ?? "—"}</Row>
        <Row label={t("inStock")}>{t("sinceDays", { day: fmtDay(s.acquired_on), n: s.days_in_stock })}</Row>
        <Row label={t("asking")}>{fmtInr(s.asking_price)}</Row>
        {isOwner && <Row label={t("purchase")}>{fmtInr(s.purchase_price)}</Row>}
        {margin !== null && (
          <Row label={t(s.sold_price ? "margin" : "marginAtAsking")}>
            <span className={margin < 0 ? "text-danger" : ""}>{fmtInr(margin)}</span>
          </Row>
        )}
        {s.status === "reserved" && (
          <Row label={t("reservedFor")}>
            {s.reserved_customer_name} · {fmtPhone(s.reserved_customer_phone ?? "")} · {t("until", { day: fmtDay(s.reserved_until) })}
          </Row>
        )}
        {s.status === "sold" && (
          <>
            <Row label={t("soldTo")}>{s.sold_customer_name}</Row>
            <Row label={t("soldAt")}>{fmtDateTime(s.sold_at)}</Row>
          </>
        )}
        {s.due_id && (
          <Row label={t("balance")}>
            {isOwner ? <Link href={`/dues/${s.due_id}`} className="text-primary underline">{t("openDue")}</Link> : t("inDues")}
          </Row>
        )}
        {s.withdrawn_reason && <Row label={t("withdrawReason")}>{s.withdrawn_reason}</Row>}
      </Card>
      {/* Ageing alert for items sitting 90+ days */}
      {s.days_in_stock >= 90 && (s.status === "available" || s.status === "reserved") && (
        <Card className="flex items-start gap-3 border-danger/30 bg-danger/5 p-3">
          <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-danger" />
          <div className="text-sm">
            <p className="font-medium text-danger">{t("ageAlert", { n: s.days_in_stock })}</p>
            <p className="text-muted">{t("ageHint")}</p>
          </div>
        </Card>
      )}

      {s.description && <p className="text-sm">{s.description}</p>}

      {/* Internal dealer remarks — editable inline */}
      <RemarksCard stockId={id} initial={s.remarks} editable={editable} onSaved={(r) => setS({ ...s, remarks: r })} />

      {error && <p className="text-sm text-danger">{error}</p>}
      {editable && (
        <div className="flex flex-wrap gap-2">
          {(s.status === "available" || s.status === "reserved") && (
            <Button className="flex-1" onClick={() => open("sell")} data-testid="action-sell">{t("sell")}</Button>
          )}
          {s.status === "available" && (
            <Button variant="outline" className="flex-1" onClick={() => open("reserve")} data-testid="action-reserve">
              {t("reserve")}
            </Button>
          )}
          {(s.status === "reserved" || s.status === "withdrawn") && (
            <Button variant="outline" className="flex-1" disabled={busy} onClick={() => act("release", {})}>
              {t(s.status === "reserved" ? "release" : "relist")}
            </Button>
          )}
          <Button variant="ghost" onClick={() => open("price")}>{t("editPrice")}</Button>
          {s.status !== "withdrawn" && (
            <Button variant="ghost" onClick={() => open("withdraw")}>{t("withdraw")}</Button>
          )}
        </div>
      )}

      {(s.status === "available" || s.status === "reserved") && (
        <StockMatches stockId={s.id} available={s.status === "available"} />
      )}

      {isOwner && priceHistory.length > 0 && (
        <Card className="space-y-2 p-3">
          <h2 className="flex items-center gap-2 text-sm font-semibold">
            <History className="h-4 w-4" /> {t("priceHistory")}
          </h2>
          <div className="divide-y divide-border text-sm">
            {priceHistory.map((h, i) => (
              <div key={i} className="flex items-center justify-between gap-2 py-1.5">
                <div>
                  <span className="text-muted line-through">{fmtInr(h.old_price)}</span>
                  {" → "}
                  <span className="font-medium">{fmtInr(h.new_price)}</span>
                </div>
                <div className="text-right text-xs text-muted">
                  {h.changed_by && <span>{h.changed_by} · </span>}
                  {fmtDateTime(h.at)}
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}

      {(sheet === "reserve" || sheet === "sell") && (
        <Sheet open onOpenChange={(o) => !o && setSheet(null)} title={t(sheet)}>
          <div className="space-y-3">
            <Input inputMode="numeric" placeholder={t("customerPhone")} value={phone}
              onChange={(e) => setPhone(e.target.value)} data-testid="cust-phone" />
            <Input placeholder={t("customerName")} value={name}
              onChange={(e) => setName(e.target.value)} data-testid="cust-name" />
            {sheet === "reserve" ? (
              <label className="block space-y-1">
                <span className="text-xs text-muted">{t("holdUntil")}</span>
                <Input type="date" min={todayIst()} value={until} onChange={(e) => setUntil(e.target.value)} />
              </label>
            ) : (
              <>
                <div className="grid grid-cols-2 gap-2">
                  <label className="space-y-1">
                    <span className="text-xs text-muted">{t("soldPrice")}</span>
                    <Input inputMode="decimal" value={price} data-testid="sell-price"
                      onChange={(e) => setPrice(e.target.value.replace(/[^\d.]/g, ""))} />
                  </label>
                  <label className="space-y-1">
                    <span className="text-xs text-muted">{t("received")}</span>
                    <Input inputMode="decimal" value={received} data-testid="sell-received"
                      onChange={(e) => setReceived(e.target.value.replace(/[^\d.]/g, ""))} />
                  </label>
                </div>
                {balance > 0 && (
                  <div className="space-y-1 rounded-xl bg-secondary/15 p-2 text-sm" data-testid="sell-balance">
                    <p>{t("balanceToDues", { amount: fmtInr(balance) })}</p>
                    <label className="flex items-center gap-2 text-xs text-muted">
                      {t("balanceDueOn")}
                      <input type="date" min={todayIst()} value={balanceOn}
                        onChange={(e) => setBalanceOn(e.target.value)}
                        className="h-8 rounded-lg border border-border bg-surface px-2" />
                    </label>
                  </div>
                )}
                <p className="text-xs text-muted">{t("noMoneyNote")}</p>
              </>
            )}
            {error && <p className="text-sm text-danger">{error}</p>}
            <Button className="w-full" size="lg" data-testid="sheet-submit"
              disabled={busy || !customerOk || (sheet === "sell" && !(Number(price) > 0))}
              onClick={() =>
                sheet === "reserve"
                  ? act("reserve", { customer: { name, phone }, until })
                  : act("sell", {
                      customer: { name, phone },
                      sold_price: price,
                      amount_received: received || "0",
                      balance_due_on: balance > 0 ? balanceOn : null,
                    })
              }>
              {t(sheet === "reserve" ? "confirmReserve" : "confirmSell")}
            </Button>
          </div>
        </Sheet>
      )}
      {sheet === "withdraw" && (
        <Sheet open onOpenChange={(o) => !o && setSheet(null)} title={t("withdraw")}>
          <div className="space-y-3">
            <Input placeholder={t("withdrawReason")} value={reason} autoFocus onChange={(e) => setReason(e.target.value)} />
            <Button variant="danger" className="w-full" disabled={busy || reason.trim().length < 3}
              onClick={() => act("withdraw", { reason })}>
              {t("withdraw")}
            </Button>
          </div>
        </Sheet>
      )}
      {sheet === "price" && (
        <Sheet open onOpenChange={(o) => !o && setSheet(null)} title={t("editPrice")}>
          <div className="space-y-3">
            <Input inputMode="decimal" value={price} autoFocus
              onChange={(e) => setPrice(e.target.value.replace(/[^\d.]/g, ""))} />
            {error && <p className="text-sm text-danger">{error}</p>}
            <Button className="w-full" disabled={busy || !(Number(price) > 0)}
              onClick={async () => {
                setBusy(true);
                try {
                  setS(await apiJson.patch<StockItem>(`/v1/stock/${id}`, { asking_price: price }));
                  setSheet(null);
                } catch (e) {
                  setError(errText(t, e));
                } finally {
                  setBusy(false);
                }
              }}>
              {common("save")}
            </Button>
          </div>
        </Sheet>
      )}
    </div>
  );
}
