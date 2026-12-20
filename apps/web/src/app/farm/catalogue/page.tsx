"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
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
      <h1 className="text-xl font-semibold">{t("title")}</h1>
      <div className="flex flex-wrap gap-x-5">
        <Link className="inline-flex min-h-11 items-center text-sm font-medium text-primary underline" href={"/browse?kind=tractor&l=" + locale}>
          {t("used")}
        </Link>
        <Link className="inline-flex min-h-11 items-center text-sm font-medium text-primary underline" href="/farm/buy">
          {t("contact")}
        </Link>
      </div>
      <label className="block space-y-1">
        <span className="text-sm font-medium">{t("search")}</span>
        <Input type="search" value={query} onChange={(event) => setQuery(event.target.value)} />
      </label>
      {failed ? <ErrorState onRetry={load} /> : !results ? <LoadingSkeleton /> :
        results.length === 0 ? <EmptyState title={t("empty")} /> : (
          <ul className="grid gap-2">
            {results.map(({ brand, model, hp, drive }) => (
              <li key={JSON.stringify([brand, model])}>
                <Card className="space-y-1">
                  <h2 className="font-medium">{brand} {model}</h2>
                  {(hp !== null || drive) && (
                    <p className="flex flex-wrap gap-x-3 text-sm text-muted">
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
