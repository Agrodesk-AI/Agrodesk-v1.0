"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import { MessageCircle, Phone, Tractor } from "lucide-react";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { ErrorState, LoadingSkeleton } from "@/components/ui/screen-state";
import { apiJson } from "@/lib/api";
import type { Interest } from "@/lib/types";

/** Farmer's buying requests + the "Buying a tractor?" entry point. */
export function InterestList({ showEntry = true }: { showEntry?: boolean }) {
  const t = useTranslations("farm");
  const [items, setItems] = useState<Interest[] | null>(null);

  const [failed, setFailed] = useState(false);
  const load = () => {
    setFailed(false);
    return apiJson.get<Interest[]>("/v1/farmer/interests").then(setItems).catch(() => setFailed(true));
  };
  useEffect(() => {
    load();
  }, []);

  async function cancel(id: string) {
    await apiJson.post<Interest>(`/v1/farmer/interests/${id}/cancel`, {});
    load();
  }

  const open = (items ?? []).filter((i) => ["routing", "assigned", "waitlist"].includes(i.status));

  return (
    <div className="space-y-3">
      {showEntry && <Link href="/farm/buy" className="block" data-testid="buy-cta">
        <Card className="flex items-center gap-3 border-primary/40 bg-primary/5">
          <Tractor className="h-8 w-8 shrink-0 text-primary" />
          <div>
            <p className="font-medium">{t("buyCta")}</p>
            <p className="text-sm text-muted">{t("buyCtaBody")}</p>
          </div>
        </Card>
      </Link>}
      {!showEntry && <h2 className="text-title-3-semibold">{t("myRequests")}</h2>}
      {failed ? <ErrorState onRetry={load} /> : !showEntry && (
        items === null ? <LoadingSkeleton /> : open.length === 0 && <p className="text-body-regular text-text-secondary">{t("noOpenRequests")}</p>
      )}

      {open.length > 0 && (
        <div className="space-y-2">
          {showEntry && <p className="text-xs text-muted">{t("myRequests")}</p>}
          {open.map((i) => {
            const digits = i.dealer_phone?.replace(/\D/g, "") ?? "";
            return (
              <Card key={i.id} className="space-y-2" data-testid="interest-card">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="min-w-0 text-body-medium [overflow-wrap:anywhere]">
                    {i.brand_hint ?? t("anyBrand")}
                    {(i.hp_min || i.hp_max) && (
                      <span className="text-muted"> · {i.hp_min}–{i.hp_max} HP</span>
                    )}
                  </p>
                  <Badge tone={i.status === "assigned" ? "primary" : "default"}>
                    {t(`status.${i.status}`)}
                  </Badge>
                </div>
                {i.status === "assigned" && i.dealer_name && (
                  <div className="flex items-center justify-between gap-2 text-sm">
                    <span>{i.dealer_name}</span>
                    {digits && (
                      <span className="flex gap-3">
                        <a href={`tel:+${digits}`} className="flex items-center gap-1 text-primary">
                          <Phone className="h-4 w-4" /> {t("call")}
                        </a>
                        <a
                          href={`https://wa.me/${digits}`}
                          target="_blank"
                          rel="noreferrer"
                          className="flex items-center gap-1 text-primary"
                        >
                          <MessageCircle className="h-4 w-4" /> {t("whatsapp")}
                        </a>
                      </span>
                    )}
                  </div>
                )}
                <button
                  onClick={() => cancel(i.id)}
                  className="min-h-12 rounded-md text-body-2-medium text-text-secondary hover:underline focus-visible:ring-2 focus-visible:ring-border-focus-ring"
                  data-testid="interest-cancel"
                >
                  {t("cancel")}
                </button>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}
