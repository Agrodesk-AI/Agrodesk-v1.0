"use client";

import { EmptyState } from "@/components/ui/empty";
import { ErrorState, LoadingSkeleton } from "@/components/ui/screen-state";
import { useCallback, useEffect, useState } from "react";
import { useTranslations } from "next-intl";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { apiJson } from "@/lib/api";
import { KINDS, fmtDate, rupees, type Kind, type Listing, type Need, type RateUnit } from "@/lib/rentals";
import { cn } from "@/lib/utils";

const UNITS: RateUnit[] = ["hour", "day", "acre"];
const selectCls = "h-12 w-full rounded-xl border border-border bg-surface px-3 text-base";

/** Owner view: my equipment, add a listing, and nearby farmers who need it. */
export default function MyEquipmentPage() {
  const t = useTranslations("rent");
  const [listings, setListings] = useState<Listing[]>([]);
  const [needs, setNeeds] = useState<Need[]>([]);
  const [editor, setEditor] = useState<Listing | "new" | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadFailed, setLoadFailed] = useState(false);

  const load = useCallback(() => {
    setLoadFailed(false);
    setLoading(true);
    void Promise.all([
      apiJson.get<Listing[]>("/v1/rentals/listings/mine"),
      apiJson.get<Need[]>("/v1/rentals/needs/nearby"),
    ]).then(([mine, nearby]) => {
      setListings(mine);
      setNeeds(nearby);
    }).catch(() => setLoadFailed(true)).finally(() => setLoading(false));
  }, []);
  useEffect(load, [load]);

  async function setStatus(l: Listing, status: Listing["status"]) {
    try {
      await apiJson.patch<Listing>(`/v1/rentals/listings/${l.id}`, { status });
      load();
    } catch {
      setLoadFailed(true);
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-semibold">{t("myEquipment")}</h1>
        {!editor && <Button size="sm" className="rounded-full" onClick={() => setEditor("new")} data-testid="add-listing">+ {t("addListing")}</Button>}
      </div>

      {loadFailed ? <ErrorState onRetry={load} /> : loading && <LoadingSkeleton />}

      {editor && (
        <ListingForm
          listing={editor === "new" ? undefined : editor}
          onDone={() => { setEditor(null); load(); }}
          onCancel={() => setEditor(null)}
        />
      )}

      {!loading && !loadFailed && listings.length === 0 && <EmptyState title={t("noOwnListings")} />}
      {listings.map((l) => (
        <Card key={l.id} className="space-y-1">
          <div className="flex items-start justify-between gap-2">
            <div>
              <p className="font-medium">{l.title}</p>
              <p className="text-xs text-muted">
                {t(`kind.${l.kind}`)} · {rupees(l.rate_paise)}/{t(`unit.${l.rate_unit}`)}
              </p>
            </div>
            <Badge tone={l.status === "active" ? "primary" : "default"}>{t(`listingStatus.${l.status}`)}</Badge>
          </div>
          <div className="flex flex-wrap gap-1">
            <Button type="button" variant="ghost" size="sm" className="rounded-full text-primary" disabled={!!editor} onClick={() => setEditor(l)}>
              {t("editListing")}
            </Button>
            {l.status === "active" ? (
              <button type="button" className="px-2 text-xs text-muted hover:underline disabled:opacity-50" disabled={!!editor} onClick={() => setStatus(l, "paused")}>{t("pause")}</button>
            ) : (
              <button type="button" className="px-2 text-xs text-primary hover:underline disabled:opacity-50" disabled={!!editor} onClick={() => setStatus(l, "active")}>{t("resume")}</button>
            )}
            <button type="button" className="px-2 text-xs text-muted hover:underline disabled:opacity-50" disabled={!!editor} onClick={() => setStatus(l, "removed")}>{t("remove")}</button>
          </div>
        </Card>
      ))}

      <div className="space-y-2">
        <p className="text-xs text-muted">{t("nearbyNeeds")}</p>
        {needs.length === 0 ? (
          <Card><p className="text-sm text-muted">{t("noNeeds")}</p></Card>
        ) : (
          needs.map((n) => (
            <Card key={n.id} className="space-y-0.5 py-3">
              <p className="font-medium">
                {t(`kind.${n.kind}`)}{n.acreage ? ` · ${n.acreage} ${t("acres")}` : ""}
              </p>
              <p className="text-xs text-muted">
                {n.renter_name} · {n.tehsil_name} · {fmtDate(n.start_date)}–{fmtDate(n.end_date)}
                {n.budget_paise ? ` · ${rupees(n.budget_paise)}` : ""}
              </p>
              {n.notes && <p className="text-sm">{n.notes}</p>}
            </Card>
          ))
        )}
      </div>
    </div>
  );
}

function ListingForm({ listing, onDone, onCancel }: {
  listing?: Listing;
  onDone: () => void;
  onCancel: () => void;
}) {
  const t = useTranslations("rent");
  const [kind, setKind] = useState<Kind>("tractor");
  const [title, setTitle] = useState("");
  const [hp, setHp] = useState("");
  const [rate, setRate] = useState(listing ? String(listing.rate_paise / 100) : "");
  const [unit, setUnit] = useState<RateUnit>(listing?.rate_unit ?? "hour");
  const [operator, setOperator] = useState(listing?.operator_included ?? false);
  const [fuel, setFuel] = useState(listing?.fuel_included ?? false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const ratePaise = Math.round(Number(rate) * 100);
  const validRate = ratePaise >= 1 && ratePaise <= 10_000_000;
  const validHp = !hp || (Number(hp) >= 5 && Number(hp) <= 200);
  const valid = validRate && (listing !== undefined || (title.trim().length >= 2 && validHp));

  async function submit() {
    if (!valid || busy) return;
    setBusy(true);
    setError(null);
    try {
      const terms = {
        rate_paise: ratePaise, rate_unit: unit,
        operator_included: operator, fuel_included: fuel,
      };
      if (listing) {
        await apiJson.patch<Listing>(`/v1/rentals/listings/${listing.id}`, terms);
      } else {
        await apiJson.post<Listing>("/v1/rentals/listings", {
          ...terms, kind, title: title.trim(), hp: hp ? Number(hp) : null,
        });
      }
      onDone();
    } catch {
      setError(t("errors.generic"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card className="space-y-3">
      {listing ? (
        <h2 className="font-semibold">{listing.title}</h2>
      ) : (
        <>
          <select aria-label={t("allKinds")} className={selectCls} value={kind} onChange={(e) => setKind(e.target.value as Kind)} data-testid="listing-kind">
            {KINDS.map((k) => <option key={k} value={k}>{t(`kind.${k}`)}</option>)}
          </select>
          <Input aria-label={t("titlePlaceholder")} placeholder={t("titlePlaceholder")} maxLength={120} value={title} onChange={(e) => setTitle(e.target.value)} data-testid="listing-title" />
        </>
      )}
      <div className="flex gap-2">
        {!listing && <Input aria-label="HP" inputMode="numeric" placeholder="HP" value={hp} onChange={(e) => setHp(e.target.value.replace(/\D/g, ""))} className="w-24" />}
        <Input aria-label={t("ratePlaceholder")} inputMode="decimal" placeholder={t("ratePlaceholder")} value={rate} onChange={(e) => setRate(e.target.value.replace(/[^\d.]/g, ""))} data-testid="listing-rate" />
      </div>
      <div className="flex gap-2">
        {UNITS.map((u) => (
          <button
            key={u}
            type="button"
            aria-pressed={unit === u}
            onClick={() => setUnit(u)}
            className={cn("rounded-full border px-3 py-1 text-sm",
              unit === u ? "border-primary bg-primary/10 text-primary" : "border-border text-muted")}
          >
            /{t(`unit.${u}`)}
          </button>
        ))}
      </div>
      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" checked={operator} onChange={(e) => setOperator(e.target.checked)} className="h-5 w-5" />
        {t("withOperator")}
      </label>
      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" checked={fuel} onChange={(e) => setFuel(e.target.checked)} className="h-5 w-5" />
        {t("withFuel")}
      </label>
      <p className="text-xs leading-relaxed text-muted">{t("disclaimer")}</p>
      <div className="flex gap-2">
        <Button type="button" variant="outline" className="flex-1 rounded-full" disabled={busy} onClick={onCancel}>{t("cancel")}</Button>
        <Button type="button" className="flex-1 rounded-full" disabled={!valid || busy} onClick={submit} data-testid="listing-save">{t("save")}</Button>
      </div>
      {error && <p className="text-sm text-danger">{error}</p>}
    </Card>
  );
}
