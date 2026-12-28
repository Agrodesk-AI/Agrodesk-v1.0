"use client";

import { ErrorState, LoadingSkeleton } from "@/components/ui/screen-state";
import { useEffect, useState } from "react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import Image from "next/image";
import {
  RiBookOpenLine, RiChat3Line, RiCustomerService2Line, RiGroupLine,
  RiMapPinLine, RiMicLine, RiStore2Line, RiToolsLine, RiArrowRightLine,
} from "@remixicon/react";
import { ButtonLink } from "@/components/base/buttons/button";
import { cx } from "@/utils/cx";
import { InterestList } from "@/components/interest-list";
import { apiJson } from "@/lib/api";
import { useLocaleCtx } from "@/lib/i18n/provider";
import { uiLocaleFor } from "@/lib/languages";
import type { FarmerMe, NearbyTehsil } from "@/lib/types";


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
    { href: "/farm/catalogue", key: "tileBuy", Icon: RiBookOpenLine, color: "bg-chart-1/15" },
    { href: "/browse?kind=tractor&l=" + locale, key: "dealerStock", Icon: RiStore2Line, color: "bg-chart-2/15" },
    { href: "/farm/rent", key: "tileRent", Icon: RiToolsLine, color: "bg-chart-3/15" },
    { href: "/farm/community", key: "tileCommunity", Icon: RiGroupLine, color: "bg-chart-4/15" },
  ] as const;

  return (
    <div className="space-y-5 pb-4 text-text-primary [overflow-wrap:anywhere]">
      {me.status === "suspended" || me.status === "warned" ? (
        <p role="alert" className="text-body-medium text-text-error-primary">{t(me.status)}</p>
      ) : null}
      <header className="space-y-1">
        <h1 className="text-title-2-medium">{t("greeting", { name: me.display_name })}</h1>
        <p className="flex items-center gap-1 text-body-2-regular text-text-secondary">
          <RiMapPinLine className="size-4 shrink-0" aria-hidden />{place}
        </p>
      </header>

      <section className="relative isolate overflow-hidden rounded-3xl border border-border-button-default bg-accent-500/10 p-4 sm:p-8 sm:min-h-56">
        <Image src="/landing/home.webp" fill priority alt="" sizes="(max-width: 1024px) 100vw, 960px"
          className="-z-20 object-cover opacity-40 [mask-image:linear-gradient(to_right,transparent,black)]" />
        <Image src="/landing/kisan.webp" alt="" width={200} height={260} priority
          className="absolute inset-e-0 top-0 -z-10 h-full w-2/5 object-cover object-top [mask-image:linear-gradient(to_right,transparent,black_32%)] sm:w-48 sm:object-center" />
        <div className="max-w-[60%] space-y-1">
          <h2 className="text-title-1-medium">{t("kisanMitraTitle")}</h2>
          <p className="text-body-regular">{t("kisanMitraBody")}</p>
        </div>
        <div className="mt-4 flex flex-wrap gap-2">
          <ButtonLink href="/farm/chat#talk" leadingIcon={RiMicLine} className="min-h-12 rounded-full px-4">{t("talk")}</ButtonLink>
          <ButtonLink href="/farm/chat" data-testid="kisan-mitra-bar" variant="secondary" leadingIcon={RiChat3Line} className="min-h-12 rounded-full px-4">{t("chatAction")}</ButtonLink>
        </div>
      </section>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {tiles.map(({ href, key, Icon, color }) => (
          <Link key={key} href={href} className="group flex flex-col items-center gap-2 rounded-3xl border border-border-button-default bg-background-primary-default p-3 text-center text-body-medium outline-none hover:bg-background-secondary-hover focus-visible:ring-2 focus-visible:ring-border-focus-ring">
            <span className={cx("grid size-14 place-items-center rounded-full motion-safe:transition-transform motion-safe:group-hover:scale-105", color)}>
              <Icon className="size-7" aria-hidden />
            </span>
            {t(key)}
          </Link>
        ))}
      </div>

      <div className="grid items-start gap-4 md:grid-cols-2">
        <InterestList />
        <Link href="/farm/support" data-testid="support-bar" className="flex items-center gap-3 rounded-3xl border border-border-button-default bg-background-primary-default p-4 outline-none hover:bg-background-secondary-hover focus-visible:ring-2 focus-visible:ring-border-focus-ring">
          <RiCustomerService2Line className="size-7 shrink-0" aria-hidden />
          <div>
            <p className="text-body-medium">{st("title")}</p>
            <p className="text-body-2-regular text-text-secondary">{st("supportBarBody")}</p>
          </div>
          <RiArrowRightLine className="ms-auto size-5 shrink-0 rtl:rotate-180" aria-hidden />
        </Link>
      </div>
      {around.length > 0 && (
        <section className="space-y-2">
          <h2 className="text-headline-medium">{around[0].rank === 99 ? t("sameDistrict") : t("nearbyTehsils")}</h2>
          <ul className="flex flex-wrap gap-2">
            {around.map((n) => <li key={n.id} className="rounded-full bg-background-secondary-default px-3 py-1 text-body-2-regular">{n.name}</li>)}
          </ul>
        </section>
      )}
    </div>
  );
}
