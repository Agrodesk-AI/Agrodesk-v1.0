"use client";

import { EmptyState } from "@/components/ui/empty";
import { ErrorState, LoadingSkeleton } from "@/components/ui/screen-state";
import { useEffect, useState } from "react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import { Star, Wrench } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Sheet } from "@/components/ui/sheet";
import { TrustBadges } from "@/components/trust-badges";
import { ApiError, apiJson } from "@/lib/api";
import {
  KINDS, fmtDate, isoDay, rupees,
  type Booking, type Kind, type Listing, type Need,
} from "@/lib/rentals";
import { Chip } from "@/components/ui/chip";

/** Find equipment near me, request it, and see my bookings. */
export default function RentPage() {
  const t = useTranslations("rent");
  const [search, setSearch] = useState("");
  const [kind, setKind] = useState<Kind | null>(null);
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [listings, setListings] = useState<Listing[] | null>(null);
  const [bookings, setBookings] = useState<Booking[]>([]);
  const [listingFailed, setListingFailed] = useState(false);
  const [listingAttempt, setListingAttempt] = useState(0);
  const [bookingFailed, setBookingFailed] = useState(false);
  const [picked, setPicked] = useState<Listing | null>(null);
  const [needOpen, setNeedOpen] = useState(false);
  const [needVersion, setNeedVersion] = useState(0);

  useEffect(() => {
    let live = true;
    setListingFailed(false);
    setListings(null);
    const q = new URLSearchParams();
    if (kind) q.set("kind", kind);
    if (start && end) {
      q.set("start_date", start);
      q.set("end_date", end);
    }
    apiJson.get<Listing[]>(`/v1/rentals/listings?${q}`)
      .then((r) => { if (live) setListings(r); })
      .catch(() => { if (live) setListingFailed(true); });
    return () => {
      live = false;
    };
  }, [kind, start, end, listingAttempt]);

  const loadBookings = () => {
    setBookingFailed(false);
    return apiJson.get<Booking[]>("/v1/rentals/bookings").then(setBookings)
      .catch(() => setBookingFailed(true));
  };
  useEffect(() => {
    loadBookings();
  }, []);

  const terms = search.trim().toLocaleLowerCase().split(/\s+/);
  const matches = listings?.filter(listing => {
    const description = [listing.title, t(`kind.${listing.kind}`), listing.tehsil_name].join(" ").toLocaleLowerCase();
    return terms.every(term => description.includes(term));
  });
  const active = bookings.filter((b) => !["declined", "cancelled", "rated", "resolved"].includes(b.state));

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-title-2-semibold">{t("title")}</h1>
        {active.length > 0 && (
          <a href="#rental-bookings" className="inline-flex min-h-12 items-center rounded-full px-3 text-body-medium focus-visible:ring-2 focus-visible:ring-border-focus-ring lg:hidden">
            {t("myBookings")} ({active.length})
          </a>
        )}
        <Link href="/farm/rent/mine" className="flex min-h-12 items-center gap-2 rounded-full border border-border-button-default bg-background-primary-default px-4 text-body-medium focus-visible:ring-2 focus-visible:ring-border-focus-ring">
          <Wrench className="h-4 w-4" /> {t("myEquipment")}
        </Link>
      </div>

      <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
        <div className="min-w-0 space-y-4">
          <div className="space-y-2">
            <label className="block space-y-1">
              <span className="text-body-medium">{t("searchEquipment")}</span>
              <Input type="search" value={search} onChange={event => setSearch(event.target.value)} />
            </label>
            <div className="flex gap-2 overflow-x-auto pb-1">
              <Chip active={kind === null} onClick={() => setKind(null)}>{t("allKinds")}</Chip>
              {KINDS.map((k) => (
                <Chip key={k} active={kind === k} onClick={() => setKind(k)}>{t(`kind.${k}`)}</Chip>
              ))}
            </div>
            <div className="grid grid-cols-2 gap-2">
              <label className="min-w-0 space-y-1 text-body-2-medium">{t("startDate")}
                <Input type="date" min={isoDay(0)} value={start} onChange={e => setStart(e.target.value)} />
              </label>
              <label className="min-w-0 space-y-1 text-body-2-medium">{t("endDate")}
                <Input type="date" min={start || isoDay(0)} value={end} onChange={e => setEnd(e.target.value)} />
              </label>
            </div>
          </div>

          {listingFailed ? <ErrorState onRetry={() => setListingAttempt((n) => n + 1)} /> :
            !matches ? <LoadingSkeleton /> : matches.length === 0 ? (
            <EmptyState title={t(search.trim() ? "noMatches" : "noListings")} />
          ) : (
            <div className="grid items-start gap-3 sm:grid-cols-2" data-testid="listing-list">
              {matches.map((l) => (
                <Card key={l.id} className="flex h-full min-w-0 flex-col gap-3 [overflow-wrap:anywhere]">
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <p className="text-headline-medium">{l.title}</p>
                      <p className="text-xs text-muted">
                        {t(`kind.${l.kind}`)}{l.hp ? ` · ${l.hp} HP` : ""} · {l.owner_name} · {l.tehsil_name}
                      </p>
                      {l.verified && <Badge tone="primary">{t("verified")}</Badge>}
                      <TrustBadges badges={l.owner_badges} />
                    </div>
                    <p className="text-end text-body-medium">
                      {rupees(l.rate_paise)}<span className="text-xs font-normal text-muted">/{t(`unit.${l.rate_unit}`)}</span>
                    </p>
                  </div>
                  <div className="mt-auto flex flex-col gap-2 text-body-2-regular text-text-secondary">
                    <span className="flex flex-wrap gap-2">
                      {l.operator_included && <span>{t("withOperator")}</span>}
                      {l.fuel_included && <span>{t("withFuel")}</span>}
                      {l.owner_rating !== null && (
                        <span className="flex items-center gap-0.5">
                          <Star className="h-3 w-3 fill-current" /> {l.owner_rating} ({l.owner_rating_count})
                        </span>
                      )}
                    </span>
                    <Button className="w-full" onClick={() => setPicked(l)} data-testid="listing-request">{t("request")}</Button>
                  </div>
                </Card>
              ))}
            </div>
          )}
        </div>
        <div className="min-w-0 space-y-4">
          {active.length > 0 && (
            <div id="rental-bookings" tabIndex={-1} className="space-y-2">
              <h2 className="text-title-3-semibold">{t("myBookings")}</h2>
              {active.map((b) => (
                <Link key={b.id} href={`/farm/rent/bookings/${b.id}`} className="block">
                  <Card className="flex items-center justify-between gap-2 py-3">
                    <div className="min-w-0">
                      <p className="truncate font-medium">{b.listing_title}</p>
                      <p className="text-xs text-muted">
                        {b.my_role === "owner" ? b.renter_name : b.owner_name} · {fmtDate(b.start_date)}–{fmtDate(b.end_date)}
                      </p>
                    </div>
                    <Badge tone={b.allowed_actions.some((a) => a !== "share_contact") ? "hot" : "default"}>
                      {t(`state.${b.state}`)}
                    </Badge>
                  </Card>
                </Link>
              ))}
            </div>
          )}

          <Card className="flex items-center justify-between gap-2 py-3">
            <p className="text-sm text-muted">{needVersion > 0 ? t("needPosted") : t("postNeedHint")}</p>
            <Button size="sm" variant="outline" onClick={() => setNeedOpen(true)} data-testid="post-need">
              {t("postNeed")}
            </Button>
          </Card>

          <OpenNeeds key={needVersion} />

          {bookingFailed && <ErrorState onRetry={loadBookings} />}
        </div>
      </div>

      <NeedSheet
        open={needOpen}
        defaultKind={kind ?? "tractor"}
        onClose={() => setNeedOpen(false)}
        onDone={() => {
          setNeedOpen(false);
          setNeedVersion((version) => version + 1);
        }}
      />
      <RequestSheet
        listing={picked}
        defaultStart={start}
        defaultEnd={end}
        onClose={() => setPicked(null)}
        onDone={() => {
          setPicked(null);
          loadBookings();
        }}
      />

      <p className="text-xs text-muted-foreground leading-relaxed">{t("disclaimer")}</p>
    </div>
  );
}

function OpenNeeds() {
  const t = useTranslations("rent");
  const [needs, setNeeds] = useState<Need[]>([]);
  const [loadFailed, setLoadFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [pending, setPending] = useState<string | null>(null);
  const [cancelFailed, setCancelFailed] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    apiJson.get<Need[]>("/v1/rentals/needs/mine")
      .then((rows) => { if (active) setNeeds(rows.filter((need) => need.status === "open")); })
      .catch(() => { if (active) setLoadFailed(true); });
    return () => { active = false; };
  }, [attempt]);

  async function cancel(need: Need) {
    setPending(need.id);
    setCancelFailed(null);
    try {
      await apiJson.post(`/v1/rentals/needs/${need.id}/cancel`, {});
      setNeeds((rows) => rows.filter((row) => row.id !== need.id));
    } catch {
      setCancelFailed(need.id);
    } finally {
      setPending(null);
    }
  }

  if (loadFailed) return <ErrorState onRetry={() => {
    setLoadFailed(false);
    setAttempt((value) => value + 1);
  }} />;
  if (!needs.length) return null;
  return (
    <section className="space-y-2" aria-label={t("myOpenNeeds")}>
      <p className="text-xs text-muted">{t("myOpenNeeds")}</p>
      {needs.map((need) => (
        <Card key={need.id} className="space-y-2 py-3">
          <div className="flex items-center justify-between gap-2">
            <div>
              <p className="text-sm font-medium">{t(`kind.${need.kind}`)}</p>
              <p className="text-xs text-muted">{fmtDate(need.start_date)}–{fmtDate(need.end_date)}</p>
            </div>
            <Button size="sm" variant="outline" disabled={pending !== null} onClick={() => cancel(need)}>
              {t("cancelNeed")}
            </Button>
          </div>
          {cancelFailed === need.id && <p role="alert" className="text-xs text-danger">{t("cancelNeedFailed")}</p>}
        </Card>
      ))}
    </section>
  );
}

function RequestSheet({
  listing, defaultStart, defaultEnd, onClose, onDone,
}: {
  listing: Listing | null;
  defaultStart: string;
  defaultEnd: string;
  onClose: () => void;
  onDone: () => void;
}) {
  const t = useTranslations("rent");
  const [start, setStart] = useState(defaultStart);
  const [end, setEnd] = useState(defaultEnd);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setStart(defaultStart || isoDay(1));
    setEnd(defaultEnd || defaultStart || isoDay(1));
    setNote("");
    setError(null);
  }, [listing, defaultStart, defaultEnd]);

  async function submit() {
    if (!listing) return;
    setBusy(true);
    setError(null);
    try {
      await apiJson.post<Booking>("/v1/rentals/bookings", {
        listing_id: listing.id, start_date: start, end_date: end, note: note.trim() || null,
      });
      onDone();
    } catch (e) {
      const code = e instanceof ApiError ? e.code : "generic";
      const known = ["dates_taken", "already_requested", "too_far", "too_many_requests", "start_in_past"];
      setError(t(`errors.${known.includes(code) ? code : "generic"}`));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Sheet open={listing !== null} onOpenChange={(o) => !o && onClose()} title={listing?.title ?? ""}>
      <div className="space-y-3">
        {listing && (
          <div className="flex flex-wrap items-center gap-2 rounded-2xl border border-border bg-subtle px-3 py-2">
            <span className="font-semibold tabular-nums">
              {rupees(listing.rate_paise)}<span className="text-sm font-normal text-muted">/{t(`unit.${listing.rate_unit}`)}</span>
            </span>
            {listing.operator_included && <Badge>{t("withOperator")}</Badge>}
            {listing.fuel_included && <Badge>{t("withFuel")}</Badge>}
          </div>
        )}
        <div className="grid grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] items-center gap-2">
          <Input type="date" className="min-w-0 px-2" min={isoDay(0)} value={start} onChange={(e) => setStart(e.target.value)} />
          <span className="text-muted">–</span>
          <Input type="date" className="min-w-0 px-2" min={start} value={end} onChange={(e) => setEnd(e.target.value)} />
        </div>
        <Input placeholder={t("notePlaceholder")} value={note} onChange={(e) => setNote(e.target.value)} />
        <p className="text-xs text-muted">{t("maskedHint")}</p>
        <p className="text-xs leading-relaxed text-muted">{t("disclaimer")}</p>
        <Button className="w-full rounded-full" size="lg" disabled={!start || !end || end < start || busy} onClick={submit} data-testid="request-submit">
          {busy ? t("sending") : t("sendRequest")}
        </Button>
        {error && <p className="text-sm text-danger">{error}</p>}
      </div>
    </Sheet>
  );
}

function NeedSheet({
  open, defaultKind, onClose, onDone,
}: {
  open: boolean;
  defaultKind: Kind;
  onClose: () => void;
  onDone: () => void;
}) {
  const t = useTranslations("rent");
  const [kind, setKind] = useState<Kind>(defaultKind);
  const [start, setStart] = useState(isoDay(1));
  const [end, setEnd] = useState(isoDay(1));
  const [acres, setAcres] = useState("");
  const [budget, setBudget] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (open) setKind(defaultKind);
  }, [open, defaultKind]);

  async function submit() {
    setBusy(true);
    setError(null);
    try {
      await apiJson.post("/v1/rentals/needs", {
        kind, start_date: start, end_date: end,
        acreage: acres ? acres : null,
        budget_paise: budget ? Math.round(Number(budget) * 100) : null,
      });
      onDone();
    } catch (e) {
      const code = e instanceof ApiError ? e.code : "generic";
      setError(t(`errors.${["too_many_requests", "start_in_past"].includes(code) ? code : "generic"}`));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Sheet open={open} onOpenChange={(o) => !o && onClose()} title={t("postNeed")}>
      <div className="space-y-3">
        <select
          className="h-12 w-full rounded-xl border border-border bg-surface px-3 text-base"
          value={kind}
          onChange={(e) => setKind(e.target.value as Kind)}
        >
          {KINDS.map((k) => <option key={k} value={k}>{t(`kind.${k}`)}</option>)}
        </select>
        <div className="grid grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] items-center gap-2">
          <Input type="date" className="min-w-0 px-2" min={isoDay(0)} value={start} onChange={(e) => setStart(e.target.value)} />
          <span className="text-muted">–</span>
          <Input type="date" className="min-w-0 px-2" min={start} value={end} onChange={(e) => setEnd(e.target.value)} />
        </div>
        <div className="flex gap-2">
          <Input inputMode="decimal" placeholder={t("acres")} value={acres} onChange={(e) => setAcres(e.target.value.replace(/[^\d.]/g, ""))} />
          <Input inputMode="decimal" placeholder={t("budget")} value={budget} onChange={(e) => setBudget(e.target.value.replace(/[^\d.]/g, ""))} />
        </div>
        <p className="text-xs text-muted">{t("needHint")}</p>
        <Button className="w-full" size="lg" disabled={busy || !start || end < start} onClick={submit} data-testid="need-submit">
          {busy ? t("sending") : t("postNeed")}
        </Button>
        {error && <p className="text-sm text-danger">{error}</p>}
      </div>
    </Sheet>
  );
}
