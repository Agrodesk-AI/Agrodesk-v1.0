"use client";

import { ErrorState, LoadingSkeleton } from "@/components/ui/screen-state";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { ApiError, apiJson } from "@/lib/api";
import type { ConsentText, FarmerMe, Interest, Timeline } from "@/lib/types";
import { Chip } from "@/components/ui/chip";
import { InterestList } from "@/components/interest-list";
import { ButtonLink } from "@/components/base/buttons/button";
import { useLocaleCtx } from "@/lib/i18n/provider";
import { TextArea } from "react-aria-components";

const HP_RANGES: { key: string; min: number | null; max: number | null }[] = [
  { key: "any", min: null, max: null },
  { key: "<30", min: 10, max: 30 },
  { key: "30-40", min: 30, max: 40 },
  { key: "41-50", min: 41, max: 50 },
  { key: "51-60", min: 51, max: 60 },
  { key: "60+", min: 60, max: 150 },
];
const TIMELINES: Timeline[] = ["now", "1_3_months", "3_6_months", "later"];

export default function BuyPage() {
  const t = useTranslations("buy");
  const catalogue = useTranslations("catalogue");
  const { locale } = useLocaleCtx();
  const router = useRouter();
  const [consent, setConsent] = useState<ConsentText | null>(null);
  const [brand, setBrand] = useState("");
  const [hp, setHp] = useState("any");
  const [timeline, setTimeline] = useState<Timeline | null>(null);
  const [notes, setNotes] = useState("");
  const [agreed, setAgreed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [loadFailed, setLoadFailed] = useState(false);

  async function loadConsent() {
    setLoadFailed(false);
    const me = await apiJson.get<FarmerMe>("/v1/farmer/me");
    setConsent(await apiJson.get<ConsentText>(`/v1/farmer/interests/consent-text?lang=${me.language}`));
    setAgreed(false);
  }

  useEffect(() => {
    void loadConsent().catch(() => setLoadFailed(true));
  }, []);

  async function submit() {
    if (!consent || !timeline) return;
    setError(null);
    setBusy(true);
    const range = HP_RANGES.find((r) => r.key === hp)!;
    try {
      await apiJson.post<Interest>("/v1/farmer/interests", {
        brand_hint: brand.trim() || null,
        hp_min: range.min,
        hp_max: range.max,
        timeline,
        notes: notes.trim() || null,
        consent_granted: true,
        consent_version: consent.version,
        consent_language: consent.language,
      });
      router.replace("/farm");
    } catch (e) {
      const code = e instanceof ApiError ? e.code : "generic";
      if (code === "stale_consent_text") await loadConsent().catch(() => setLoadFailed(true));
      const known = ["already_open", "too_many_requests", "stale_consent_text"];
      setError(t(`errors.${known.includes(code) ? code : "generic"}`));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-4">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-title-2-semibold">{t("title")}</h1>
        <ButtonLink variant="secondary" href={`/browse?kind=tractor&l=${locale}`} className="min-h-12 rounded-full">{catalogue("used")}</ButtonLink>
      </header>
      <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <Card className="space-y-4 sm:p-6">
          <h2 className="text-title-3-semibold">{t("requestTitle")}</h2>
          <div className="space-y-2">
            <label htmlFor="buy-brand" className="block text-body-medium">{t("brand")}</label>
            <Input id="buy-brand" value={brand} onChange={(e) => setBrand(e.target.value)} placeholder={t("brandPlaceholder")} />
          </div>
          <fieldset className="min-w-0 space-y-2">
            <legend className="text-body-medium">{t("hp")}</legend>
            <div className="flex flex-wrap gap-2">
              {HP_RANGES.map((r) => (
                <Chip key={r.key} active={hp === r.key} onClick={() => setHp(r.key)}>
                  {r.key === "any" ? t("hpAny") : t("hpRange", { range: r.key })}
                </Chip>
              ))}
            </div>
          </fieldset>
          <fieldset className="min-w-0 space-y-2">
            <legend className="text-body-medium">{t("when")}</legend>
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
              {TIMELINES.map((tl) => (
                <Chip key={tl} active={timeline === tl} onClick={() => setTimeline(tl)}>
                  {t(`timeline.${tl}`)}
                </Chip>
              ))}
            </div>
          </fieldset>
          <div className="space-y-2">
            <label htmlFor="buy-notes" className="block text-body-medium">{t("notes")}</label>
            <TextArea id="buy-notes" rows={3} className="w-full resize-y rounded-xl border border-border-button-default bg-background-primary-default p-3 text-body-regular outline-none focus-visible:ring-2 focus-visible:ring-border-focus-ring" value={notes} onChange={(e) => setNotes(e.target.value)} maxLength={1000} />
          </div>

          {loadFailed ? <ErrorState onRetry={() => void loadConsent().catch(() => setLoadFailed(true))} /> : !consent && <LoadingSkeleton />}
          {consent && (
            <div className="space-y-2 rounded-xl bg-background-secondary-default p-4" data-testid="consent-card">
              <p className="text-body-medium">{t("consentTitle")}</p>
              <p className="text-body-regular" lang={consent.language}>{consent.text}</p>
              <label className="flex min-h-12 items-center gap-2 text-body-medium">
                <input
                  type="checkbox"
                  checked={agreed}
                  onChange={(e) => setAgreed(e.target.checked)}
                  className="h-5 w-5"
                  data-testid="consent-agree"
                />
                {t("agree")}
              </label>
            </div>
          )}

          <Button
            onClick={submit}
            disabled={!agreed || !timeline || busy}
            size="lg"
            className="w-full"
            data-testid="buy-submit"
          >
            {busy ? t("sending") : t("submit")}
          </Button>
          {error && <p role="alert" className="text-body-regular text-text-error-primary">{error}</p>}
        </Card>
        <Card className="sm:p-6"><InterestList showEntry={false} /></Card>
      </div>
    </div>
  );
}
