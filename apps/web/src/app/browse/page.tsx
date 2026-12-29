"use client";

import { Suspense, useCallback, useEffect, useState } from "react";
import { useSearchParams, useRouter } from "next/navigation";
import { NextIntlClientProvider, useTranslations } from "next-intl";
import {
  ImageOff,
  MapPin,
  MessageCircle,
  Phone,
  Search,
  Tractor,
} from "lucide-react";
import en from "@/messages/en.json";
import hi from "@/messages/hi.json";
import mr from "@/messages/mr.json";
import { apiUrl, mediaUrl } from "@/lib/api";
import { fmtInr } from "@/lib/money";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import type { BrowseItem, BrowseResponse } from "@/lib/types";

const MESSAGES = { en, hi, mr } as const;
type Lang = keyof typeof MESSAGES;
const PAGE_SIZE = 20;

function BrowseGrid() {
  const t = useTranslations("browse");
  const cond = useTranslations("stock.condition");
  const router = useRouter();
  const sp = useSearchParams();

  const [items, setItems] = useState<BrowseItem[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [offset, setOffset] = useState(0);

  const [kind, setKind] = useState(sp.get("kind") ?? "");
  const [brand, setBrand] = useState(sp.get("brand") ?? "");
  const [hpMin, setHpMin] = useState(sp.get("hp_min") ?? "");
  const [hpMax, setHpMax] = useState(sp.get("hp_max") ?? "");
  const [priceMax, setPriceMax] = useState(sp.get("price_max") ?? "");

  const load = useCallback(
    async (o: number) => {
      setLoading(true);
      const params = new URLSearchParams();
      if (kind) params.set("kind", kind);
      if (brand) params.set("brand", brand);
      if (hpMin) params.set("hp_min", hpMin);
      if (hpMax) params.set("hp_max", hpMax);
      if (priceMax) params.set("price_max", priceMax);
      params.set("limit", String(PAGE_SIZE));
      params.set("offset", String(o));
      try {
        const r = await fetch(
          apiUrl(`/v1/public/stock/browse?${params.toString()}`),
          { cache: "no-store" },
        );
        if (!r.ok) throw new Error();
        const data: BrowseResponse = await r.json();
        setItems(data.items);
        setTotal(data.total);
        setOffset(o);
      } catch {
        setItems([]);
        setTotal(0);
      } finally {
        setLoading(false);
      }
    },
    [kind, brand, hpMin, hpMax, priceMax],
  );

  useEffect(() => {
    load(0);
  }, [load]);

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    load(0);
  };

  const phone = (p: string | null) => p?.replace(/\D/g, "") ?? "";

  return (
    <div className="mx-auto w-full max-w-7xl space-y-4 p-4 pb-8">
      <div className="flex items-center gap-2">
        <Tractor className="h-6 w-6 text-primary" />
        <h1 className="text-title-2-semibold">{t("title")}</h1>
      </div>

      <form onSubmit={submit} className="flex flex-wrap gap-3 rounded-3xl border border-border-button-default bg-background-primary-default p-4">
        <select
          value={kind}
          onChange={(e) => setKind(e.target.value)}
          className="min-h-12 rounded-xl border border-border-button-default bg-background-secondary-default px-2 py-1.5 text-sm"
        >
          <option value="">{t("allKinds")}</option>
          <option value="tractor">{t("tractor")}</option>
          <option value="implement">{t("implement")}</option>
        </select>
        <input
          value={brand}
          onChange={(e) => setBrand(e.target.value)}
          placeholder={t("brand")}
          className="w-28 min-h-12 rounded-xl border border-border-button-default bg-background-secondary-default px-2 py-1.5 text-sm"
        />
        <input
          value={hpMin}
          onChange={(e) => setHpMin(e.target.value)}
          placeholder={t("hpMin")}
          type="number"
          min={1}
          max={300}
          className="w-20 min-h-12 rounded-xl border border-border-button-default bg-background-secondary-default px-2 py-1.5 text-sm"
        />
        <input
          value={hpMax}
          onChange={(e) => setHpMax(e.target.value)}
          placeholder={t("hpMax")}
          type="number"
          min={1}
          max={300}
          className="w-20 min-h-12 rounded-xl border border-border-button-default bg-background-secondary-default px-2 py-1.5 text-sm"
        />
        <input
          value={priceMax}
          onChange={(e) => setPriceMax(e.target.value)}
          placeholder={t("maxPrice")}
          type="number"
          min={0}
          className="w-28 min-h-12 rounded-xl border border-border-button-default bg-background-secondary-default px-2 py-1.5 text-sm"
        />
        <Button type="submit" size="sm">
          <Search className="h-4 w-4" /> {t("search")}
        </Button>
      </form>

      {loading ? (
        <div className="flex items-center justify-center py-12 text-muted">…</div>
      ) : items.length === 0 ? (
        <div className="flex flex-col items-center justify-center gap-2 py-12 text-center">
          <Tractor className="h-8 w-8 text-muted" />
          <p className="text-sm text-muted">{t("empty")}</p>
        </div>
      ) : (
        <>
          <p className="text-sm text-muted">
            {t("showing", { from: offset + 1, to: Math.min(offset + PAGE_SIZE, total), total })}
          </p>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {items.map((item) => {
              const ph = phone(item.dealer_phone);
              return (
                <Card key={item.id} className="overflow-hidden">
                  {item.cover_url ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img
                      src={mediaUrl(item.cover_url)}
                      alt={`${item.brand} ${item.model}`}
                      className="aspect-[4/3] w-full object-cover"
                    />
                  ) : (
                    <div className="flex aspect-[4/3] w-full items-center justify-center bg-background-secondary-default">
                      <ImageOff className="h-8 w-8 text-muted" />
                    </div>
                  )}
                  <div className="space-y-1.5 p-3">
                    <h2 className="font-semibold">
                      {item.brand} {item.model}
                    </h2>
                    <p className="text-lg font-bold tabular-nums text-primary">
                      {fmtInr(item.asking_price)}
                    </p>
                    <div className="flex flex-wrap gap-x-3 gap-y-0.5 text-xs text-muted">
                      {item.year && <span>{item.year}</span>}
                      {item.hp && <span>{item.hp} HP</span>}
                      {item.hours != null && <span>{item.hours.toLocaleString("en-IN")} h</span>}
                      <span>{cond(item.condition)}</span>
                    </div>
                    <div className="flex items-center gap-1 text-xs text-muted">
                      <MapPin className="h-3 w-3" />
                      {item.dealer_name}
                      {item.dealer_city && `, ${item.dealer_city}`}
                    </div>
                    {ph && (
                      <div className="flex gap-2 pt-1">
                        <a href={`tel:+${ph}`} className="flex-1">
                          <Button variant="outline" size="sm" className="w-full">
                            <Phone className="h-3.5 w-3.5" /> {t("call")}
                          </Button>
                        </a>
                        <a
                          href={`https://wa.me/${ph}?text=${encodeURIComponent(t("waText", { item: `${item.brand} ${item.model}` }))}`}
                          target="_blank"
                          rel="noreferrer"
                          className="flex-1"
                        >
                          <Button size="sm" className="w-full">
                            <MessageCircle className="h-3.5 w-3.5" /> {t("wa")}
                          </Button>
                        </a>
                      </div>
                    )}
                  </div>
                </Card>
              );
            })}
          </div>
          {total > PAGE_SIZE && (
            <div className="flex justify-center gap-2">
              <Button
                variant="outline"
                size="sm"
                disabled={offset === 0}
                onClick={() => load(Math.max(0, offset - PAGE_SIZE))}
              >
                {t("prev")}
              </Button>
              <Button
                variant="outline"
                size="sm"
                disabled={offset + PAGE_SIZE >= total}
                onClick={() => load(offset + PAGE_SIZE)}
              >
                {t("next")}
              </Button>
            </div>
          )}
        </>
      )}
    </div>
  );
}

function WithLang() {
  const sp = useSearchParams();
  const q = sp.get("l");
  const lang: Lang = q === "hi" || q === "mr" ? q : "en";
  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);
  return (
    <NextIntlClientProvider locale={lang} messages={MESSAGES[lang]} timeZone="Asia/Kolkata">
      <BrowseGrid />
    </NextIntlClientProvider>
  );
}

export default function BrowsePage() {
  return (
    <Suspense
      fallback={<div className="flex min-h-dvh items-center justify-center text-muted">…</div>}
    >
      <WithLang />
    </Suspense>
  );
}
