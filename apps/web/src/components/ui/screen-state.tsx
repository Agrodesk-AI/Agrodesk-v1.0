"use client";

import { AlertTriangle } from "lucide-react";
import { useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";

export function LoadingSkeleton() {
  const t = useTranslations("common");
  return (
    <section aria-busy="true" aria-label={t("loading")} role="status" data-testid="loading-skeleton"
      className="space-y-3 rounded-3xl border border-border-button-default bg-background-primary-default p-4">
      <span className="sr-only">{t("loading")}</span>
      <div aria-hidden className="space-y-3 motion-safe:animate-pulse">
        <div className="h-5 w-2/5 rounded bg-subtle" />
        <div className="h-12 rounded-lg bg-subtle" />
        <div className="h-12 rounded-lg bg-subtle" />
      </div>
    </section>
  );
}

export function ErrorState({ message, onRetry }: { message?: string; onRetry?: () => void }) {
  const t = useTranslations("common");
  return (
    <section className="space-y-3 rounded-3xl border border-border-button-default bg-background-primary-default p-4"
      data-testid="screen-error">
      <p role="alert" className="flex items-start gap-2 text-sm text-danger">
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
        {message ?? t("screenLoadFailed")}
      </p>
      <Button variant="outline" size="lg" type="button"
        onClick={onRetry ?? (() => window.location.reload())}>
        {t("tryAgain")}
      </Button>
    </section>
  );
}
