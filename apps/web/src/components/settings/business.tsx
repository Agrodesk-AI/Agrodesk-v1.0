"use client";

import { ErrorState, LoadingSkeleton } from "@/components/ui/screen-state";
import { useCallback, useEffect, useState } from "react";
import { useTranslations } from "next-intl";
import { BadgeCheck, X } from "lucide-react";
import { apiJson } from "@/lib/api";
import { errText } from "@/lib/errors";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import type { DealerProfile, Weekday } from "@/lib/types";

const DAYS: Weekday[] = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"];
const LANGS = ["mr", "hi", "en"];
const timeCls = "h-9 rounded-lg border border-border bg-surface px-2 text-sm disabled:opacity-40";

export function BusinessSection() {
  const t = useTranslations("settings");
  const [p, setP] = useState<DealerProfile | null>(null);
  const [brandDraft, setBrandDraft] = useState("");
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);

  const [loadFailed, setLoadFailed] = useState(false);
  const load = useCallback(() => {
    setLoadFailed(false);
    void apiJson.get<DealerProfile>("/v1/dealer/profile").then(setP).catch(() => setLoadFailed(true));
  }, []);
  useEffect(load, [load]);
  if (loadFailed) return <ErrorState onRetry={load} />;
  if (!p) return <LoadingSkeleton />;

  const set = (patch: Partial<DealerProfile>) => {
    setP({ ...p, ...patch });
    setMsg(null);
  };
  const setDay = (d: Weekday, span: [string, string] | null) =>
    set({ business_hours: { ...p.business_hours, [d]: span } });
  const addBrand = () => {
    const b = brandDraft.trim();
    if (b && !p.brands.some((x) => x.toLowerCase() === b.toLowerCase())) {
      set({ brands: [...p.brands, b] });
    }
    setBrandDraft("");
  };

  async function save() {
    if (!p) return;
    setSaving(true);
    try {
      setP(
        await apiJson.put<DealerProfile>("/v1/dealer/profile", {
          brands: p.brands,
          city: p.city,
          default_language: p.default_language,
          whatsapp_number: p.whatsapp_number || null,
          business_hours: p.business_hours,
        }),
      );
      setMsg({ ok: true, text: t("saved") });
    } catch (e) {
      setMsg({ ok: false, text: errText(t, e) });
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="space-y-3" data-testid="business">
      <Card className="space-y-4">
        <div className="flex items-start justify-between gap-3">
          <div>
            <p className="text-lg font-semibold">{p.name}</p>
            <p className="text-xs text-muted">{t("nameNote")}</p>
          </div>
          {p.verified ? (
            <Badge tone="primary" className="gap-1"><BadgeCheck className="h-3 w-3" /> {t("verified")}</Badge>
          ) : (
            <Badge>{t("notVerified")}</Badge>
          )}
        </div>
        {!p.verified && <p className="rounded-xl bg-subtle p-2 text-xs">{t("verifyNote")}</p>}

        <div className="space-y-1">
          <p className="text-xs text-muted">{t("brands")}</p>
          <div className="flex flex-wrap gap-2">
            {p.brands.map((b) => (
              <span key={b} className="inline-flex items-center gap-1 rounded-full bg-primary/10 px-3 py-1 text-xs text-primary">
                {b}
                <button type="button" aria-label={t("remove")}
                  onClick={() => set({ brands: p.brands.filter((x) => x !== b) })}>
                  <X className="h-3 w-3" />
                </button>
              </span>
            ))}
          </div>
          <div className="flex gap-2">
            <Input placeholder={t("addBrand")} value={brandDraft} data-testid="brand-input"
              onChange={(e) => setBrandDraft(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && addBrand()} />
            <Button variant="outline" onClick={addBrand} disabled={!brandDraft.trim()}>{t("add")}</Button>
          </div>
          <p className="text-xs text-muted">{t("brandsNote")}</p>
        </div>

        <div className="grid gap-3 sm:grid-cols-2">
          <label className="space-y-1">
            <span className="text-xs text-muted">{t("whatsapp")}</span>
            <Input inputMode="numeric" value={p.whatsapp_number ?? ""} data-testid="wa-input"
              onChange={(e) => set({ whatsapp_number: e.target.value })} />
          </label>
          <label className="space-y-1">
            <span className="text-xs text-muted">{t("city")}</span>
            <Input value={p.city ?? ""} onChange={(e) => set({ city: e.target.value })} />
          </label>
        </div>

        <div className="space-y-1">
          <p className="text-xs text-muted">{t("customerLanguage")}</p>
          <div className="flex gap-2">
            {LANGS.map((l) => (
              <button key={l} type="button" onClick={() => set({ default_language: l })}
                className={`rounded-full border px-3 py-1 text-xs ${p.default_language === l ? "border-primary bg-primary/10 text-primary" : "border-border text-muted"}`}>
                {t(`lang.${l}`)}
              </button>
            ))}
          </div>
        </div>

        <div className="space-y-2">
          <p className="text-xs text-muted">{t("hours")}</p>
          <p className="text-xs text-muted">{t("hoursNote")}</p>
          {DAYS.map((d) => {
            const span = p.business_hours[d];
            return (
              <div key={d} className="flex items-center gap-2 text-sm" data-testid={`hours-${d}`}>
                <label className="flex w-24 items-center gap-2">
                  <input type="checkbox" className="h-4 w-4 accent-primary" checked={!!span}
                    onChange={(e) => setDay(d, e.target.checked ? ["09:00", "19:00"] : null)} />
                  {t(`day.${d}`)}
                </label>
                {span ? (
                  <>
                    <input type="time" className={timeCls} value={span[0]} step={900}
                      onChange={(e) => setDay(d, [e.target.value, span[1]])} />
                    <span className="text-muted">–</span>
                    <input type="time" className={timeCls} value={span[1]} step={900}
                      onChange={(e) => setDay(d, [span[0], e.target.value])} />
                  </>
                ) : (
                  <span className="text-muted">{t("closed")}</span>
                )}
              </div>
            );
          })}
        </div>

        {msg && <p className={`text-sm ${msg.ok ? "text-primary" : "text-danger"}`}>{msg.text}</p>}
        <Button className="w-full" onClick={save} disabled={saving} data-testid="save-business">
          {t("save")}
        </Button>
      </Card>
    </section>
  );
}
