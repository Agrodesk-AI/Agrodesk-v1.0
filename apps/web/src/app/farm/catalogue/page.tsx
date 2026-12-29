"use client";

import { useCallback, useEffect, useState } from "react";
import { ButtonLink } from "@/components/base/buttons/button";
import { useTranslations } from "next-intl";
import { Card } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty";
import { Input } from "@/components/ui/input";
import { ErrorState, LoadingSkeleton } from "@/components/ui/screen-state";
import { apiJson } from "@/lib/api";
import { FARMER_CATALOGUE_PATH, type SharedTractorOut } from "@/lib/generated/farmer-catalogue";
import { useLocaleCtx } from "@/lib/i18n/provider";

export default function FarmerCataloguePage() {
  const t = useTranslations("catalogue");
  const { locale } = useLocaleCtx();
  const [models, setModels] = useState<SharedTractorOut[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [query, setQuery] = useState("");

  const load = useCallback(() => {
    setFailed(false);
    void apiJson.get<SharedTractorOut[]>(FARMER_CATALOGUE_PATH)
      .then(setModels)
      .catch(() => setFailed(true));
  }, []);
  useEffect(load, [load]);

  const terms = query.trim().toLowerCase().split(/\s+/);
  const results = models?.filter(({ brand, model }) => {
    const name = (brand + " " + model).toLowerCase();
    return terms.every((term) => name.includes(term));
  });

  return (
    <section className="space-y-4">
      <h1 className="text-title-2-semibold">{t("title")}</h1>
      <div className="grid items-end gap-3 lg:grid-cols-[minmax(0,1fr)_auto]">
        <label className="block space-y-1">
          <span className="text-body-medium">{t("search")}</span>
          <Input type="search" value={query} onChange={(event) => setQuery(event.target.value)} />
        </label>
        <div className="flex flex-wrap gap-2">
          <ButtonLink variant="secondary" className="min-h-12 rounded-full" href={"/browse?kind=tractor&l=" + locale}>
            {t("used")}
          </ButtonLink>
          <ButtonLink variant="secondary" className="min-h-12 rounded-full" href="/farm/buy">
            {t("contact")}
          </ButtonLink>
        </div>
      </div>
      {failed ? <ErrorState onRetry={load} /> : !results ? <LoadingSkeleton /> :
        results.length === 0 ? <EmptyState title={t("empty")} /> : (
          <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {results.map(({ brand, model, hp, drive }) => (
              <li key={JSON.stringify([brand, model])}>
                <Card className="h-full space-y-1 [overflow-wrap:anywhere]">
                  <h2 className="text-headline-medium">{brand} {model}</h2>
                  {(hp !== null || drive) && (
                    <p className="flex flex-wrap gap-x-3 text-body-2-regular text-text-secondary">
                      {hp !== null && <span>{t("power", { hp })}</span>}
                      {drive && <span>{drive}</span>}
                    </p>
                  )}
                </Card>
              </li>
            ))}
          </ul>
        )}
    </section>
  );
}
