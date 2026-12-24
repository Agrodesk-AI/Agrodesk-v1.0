"use client";

import { ErrorState, LoadingSkeleton } from "@/components/ui/screen-state";
import { useEffect, useState } from "react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import {
  LifeBuoy, MapPin, MessageCircle, ShoppingBag, Tractor, Users,
} from "lucide-react";
import { Card } from "@/components/ui/card";
import { InterestList } from "@/components/interest-list";
import { apiJson } from "@/lib/api";
import { useLocaleCtx } from "@/lib/i18n/provider";
import { uiLocaleFor } from "@/lib/languages";
import type { FarmerMe, NearbyTehsil } from "@/lib/types";
import { cn } from "@/lib/utils";

export default function FarmHome() {
  const t = useTranslations("farm");
  const st = useTranslations("support");
  const { locale, setLocale } = useLocaleCtx();
  const [me, setMe] = useState<FarmerMe | null>(null);
  const [nearby, setNearby] = useState<NearbyTehsil[]>([]);

  const [loadFailed, setLoadFailed] = useState(false);
  useEffect(() => {
    apiJson.get<FarmerMe>("/v1/farmer/me").then((m) => {
      setMe(m);
      const ui = uiLocaleFor(m.language);
      if (ui !== locale) setLocale(ui);
      apiJson
        .get<NearbyTehsil[]>(`/v1/locations/tehsils/${m.tehsil.id}/nearby?lang=${m.language}`)
        .then(setNearby).catch(() => setNearby([]));
    }).catch(() => setLoadFailed(true));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (loadFailed) return <ErrorState />;
  if (!me) return <LoadingSkeleton />;

  const around = nearby.filter((n) => n.rank > 0);
  const place = [me.village?.name, me.tehsil.name, me.district.name, me.state.name]
    .filter(Boolean)
    .join(", ");

  const tiles = [
    { href: "/farm/rent", key: "tileRent" as const, Icon: Tractor, color: "text-emerald-600 dark:text-emerald-400" },
    { href: "/farm/community", key: "tileCommunity" as const, Icon: Users, color: "text-blue-600 dark:text-blue-400" },
    { href: "/farm/catalogue", key: "tileBuy" as const, Icon: ShoppingBag, color: "text-amber-600 dark:text-amber-400" },
  ];

  return (
    <div className="space-y-4">
      {me.status === "suspended" && (
        <div className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">{t("suspended")}</div>
      )}
      {me.status === "warned" && (
        <div className="rounded-md bg-yellow-500/10 px-3 py-2 text-sm text-yellow-700 dark:text-yellow-400">{t("warned")}</div>
      )}
      <div className="space-y-1">
        <h1 className="text-xl font-semibold">{t("greeting", { name: me.display_name })}</h1>
        <p className="flex items-center gap-1.5 text-sm text-muted">
          <MapPin className="h-3.5 w-3.5" />
          {place}
        </p>
      </div>

      {/* Quick-access tiles */}
      <div className="grid grid-cols-3 gap-3">
        {tiles.map(({ href, key, Icon, color }) => (
          <Link key={href} href={href}>
            <Card className="flex flex-col items-center gap-2 py-4 text-center transition-colors hover:bg-muted/50">
              <Icon className={cn("h-7 w-7", color)} />
              <span className="text-xs font-medium">{t(key)}</span>
            </Card>
          </Link>
        ))}
      </div>

      <InterestList />

      {around.length > 0 && (
        <Card className="space-y-2">
          <p className="text-xs font-medium text-muted">
            {around[0].rank === 99 ? t("sameDistrict") : t("nearbyTehsils")}
          </p>
          <div className="flex flex-wrap gap-1.5">
            {around.map((n) => (
              <span key={n.id} className="rounded-full bg-muted/60 px-2.5 py-0.5 text-xs">
                {n.name}
              </span>
            ))}
          </div>
        </Card>
      )}

      {/* Kisan Mitra chat bar */}
      <Link href="/farm/chat" data-testid="kisan-mitra-bar">
        <Card className="flex items-center gap-3 border-primary/30 bg-primary/5 transition-colors hover:bg-primary/10">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-primary/10">
            <MessageCircle className="h-5 w-5 text-primary" />
          </div>
          <div className="min-w-0">
            <p className="font-medium">{t("kisanMitraTitle")}</p>
            <p className="truncate text-sm text-muted">{t("kisanMitraBody")}</p>
          </div>
        </Card>
      </Link>

      {/* Dealer support: complaints, service and parts availability */}
      <Link href="/farm/support" data-testid="support-bar">
        <Card className="flex items-center gap-3 transition-colors hover:bg-subtle">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-subtle">
            <LifeBuoy className="h-5 w-5 text-primary" />
          </div>
          <div className="min-w-0">
            <p className="font-medium">{st("title")}</p>
            <p className="truncate text-sm text-muted">{st("supportBarBody")}</p>
          </div>
        </Card>
      </Link>
    </div>
  );
}
