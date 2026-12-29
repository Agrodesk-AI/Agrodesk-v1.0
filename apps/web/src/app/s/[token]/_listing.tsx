"use client";

import { Suspense, useEffect, useState } from "react";
import { useParams, useSearchParams } from "next/navigation";
import { NextIntlClientProvider, useTranslations } from "next-intl";
import { ImageOff, MapPin, MessageCircle, Phone, Tractor } from "lucide-react";
import en from "@/messages/en.json";
import hi from "@/messages/hi.json";
import mr from "@/messages/mr.json";
import { apiUrl, mediaUrl } from "@/lib/api";
import { fmtInr } from "@/lib/money";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import type { PublicListing } from "@/lib/types";

const MESSAGES = { en, hi, mr } as const;
type Lang = keyof typeof MESSAGES;

/** Customer-facing listing from a WhatsApp share link. No login; the token is the access. */
function Listing({ token }: { token: string }) {
  const t = useTranslations("publicListing");
  const cond = useTranslations("stock.condition");
  const [d, setD] = useState<PublicListing | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    fetch(apiUrl(`/v1/public/listings/${encodeURIComponent(token)}`), { cache: "no-store" })
      .then((r) => (r.ok ? r.json() : Promise.reject(r.status)))
      .then(setD)
      .catch(() => setFailed(true));
  }, [token]);

  if (failed) {
    return (
      <div className="flex min-h-dvh flex-col items-center justify-center gap-2 p-6 text-center">
        <Tractor className="h-8 w-8 text-muted" />
        <p className="font-medium">{t("expired")}</p>
        <p className="text-sm text-muted">{t("expiredBody")}</p>
      </div>
    );
  }
  if (!d) return <div className="flex min-h-dvh items-center justify-center text-muted">…</div>;

  const title = `${d.brand} ${d.model}`;
  const phone = d.dealer_phone?.replace(/\D/g, "") ?? "";
  const waText = encodeURIComponent(t("waText", { item: title }));
  const specs: [string, string][] = [
    [t("year"), d.year ? String(d.year) : ""],
    [t("hp"), d.hp ? `${d.hp} HP` : ""],
    [t("hours"), d.hours != null ? `${d.hours.toLocaleString("en-IN")} h` : ""],
    [t("condition"), cond(d.condition)],
  ].filter(([, v]) => v) as [string, string][];

  return (
    <div className="mx-auto min-h-dvh w-full max-w-6xl space-y-4 pb-28 md:grid md:grid-cols-2 md:items-start md:gap-6 md:space-y-0 md:p-6" data-testid="public-listing">
      <div className="flex min-w-0 snap-x snap-mandatory gap-1 overflow-x-auto bg-background-secondary-default md:rounded-3xl">
        {d.photos.length === 0 ? (
          <div className="flex aspect-[4/3] w-full items-center justify-center text-muted"><ImageOff className="h-8 w-8" /></div>
        ) : (
          d.photos.map((src, i) => (
            // eslint-disable-next-line @next/next/no-img-element
            <img key={i} src={mediaUrl(src)} alt={i === 0 ? title : ""}
              className="aspect-[4/3] w-full shrink-0 snap-center object-cover" />
          ))
        )}
      </div>
      {d.photos.length > 1 && <p className="-mt-2 text-center text-xs text-muted md:col-start-1 md:row-start-2">{t("swipe", { n: d.photos.length })}</p>}

      <div className="space-y-3 px-4 md:col-start-2 md:row-start-1">
        <div>
          <h1 className="text-title-1-semibold">{title}</h1>
          {d.status === "available" && d.asking_price && (
            <p className="text-2xl font-bold tabular-nums text-primary">{fmtInr(d.asking_price)}</p>
          )}
          {d.status === "reserved" && <p className="font-medium text-accent">{t("reserved")}</p>}
          {d.status === "gone" && <p className="font-medium text-danger">{t("gone")}</p>}
        </div>

        {specs.length > 0 && (
          <Card className="grid grid-cols-2 gap-3 p-3">
            {specs.map(([k, v]) => (
              <div key={k}>
                <p className="text-xs text-muted">{k}</p>
                <p className="font-medium">{v}</p>
              </div>
            ))}
          </Card>
        )}
        {d.description && <p className="whitespace-pre-wrap text-sm">{d.description}</p>}

        <Card className="p-3">
          <p className="text-xs text-muted">{t("soldBy")}</p>
          <p className="font-medium">{d.dealer_name}</p>
          {d.dealer_city && (
            <p className="flex items-center gap-1 text-sm text-muted"><MapPin className="h-3.5 w-3.5" /> {d.dealer_city}</p>
          )}
        </Card>
        <p className="text-center text-[11px] text-muted">{t("footer")}</p>
      </div>

      {phone && d.status !== "gone" && (
        <div className="fixed inset-x-0 bottom-0 border-t border-border bg-surface/95 p-3 backdrop-blur">
          <div className="mx-auto flex max-w-lg gap-2">
            <a href={`tel:+${phone}`} className="flex-1">
              <Button variant="outline" className="w-full" size="lg"><Phone className="h-4 w-4" /> {t("call")}</Button>
            </a>
            <a href={`https://wa.me/${phone}?text=${waText}`} target="_blank" rel="noreferrer" className="flex-1">
              <Button className="w-full" size="lg"><MessageCircle className="h-4 w-4" /> {t("whatsapp")}</Button>
            </a>
          </div>
        </div>
      )}
    </div>
  );
}

function WithLang() {
  const { token } = useParams<{ token: string }>();
  const q = useSearchParams().get("l");
  const lang: Lang = q === "hi" || q === "mr" ? q : "en";
  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);
  return (
    <NextIntlClientProvider locale={lang} messages={MESSAGES[lang]} timeZone="Asia/Kolkata">
      <Listing token={token} />
    </NextIntlClientProvider>
  );
}

export default function PublicListingPage() {
  return (
    <Suspense fallback={<div className="flex min-h-dvh items-center justify-center text-muted">…</div>}>
      <WithLang />
    </Suspense>
  );
}
