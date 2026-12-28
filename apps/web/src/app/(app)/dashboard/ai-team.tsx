import { useEffect, useState } from "react";
import Image from "next/image";
import Link from "next/link";
import { RiArrowRightSLine } from "@remixicon/react";
import { useTranslations } from "next-intl";
import { apiJson } from "@/lib/api";
import type { SupportSummary } from "@/lib/support";
import type { Dashboard } from "@/lib/types";

export function AiTeam({ data }: { data: Dashboard }) {
  const t = useTranslations("dashboard");
  const identity = useTranslations("landing");
  const [support, setSupport] = useState<number | null>();

  useEffect(() => {
    let active = true;
    setSupport(undefined);
    apiJson.get<SupportSummary>("/v1/support/summary")
      .then(summary => { if (active) setSupport(summary.needs_human ?? null); })
      .catch(() => { if (active) setSupport(null); });
    return () => { active = false; };
  }, [data]);

  const assistants = [
    { id: "riva", href: "/leads", count: data.totals.open_leads },
    { id: "neel", href: "#team-today", count: data.staff.reduce((sum, person) => sum + person.done_today, 0) },
    { id: "kabir", href: "/stock", count: data.attention?.aged_stock ?? null },
    { id: "naira", href: "/support", count: support },
    { id: "mira", href: "/dues", count: data.attention?.dues_overdue ?? null },
  ] as const;

  return (
    <section aria-labelledby="ai-team-heading" data-testid="ai-team"
      className="min-w-0 rounded-3xl border border-border-button-default bg-background-primary-default p-4 lg:col-span-2">
      <h2 id="ai-team-heading" className="text-title-3-semibold text-text-primary">{t("aiTeam.title")}</h2>
      <ul className="mt-2 grid gap-1 sm:grid-cols-2 lg:grid-cols-5">
        {assistants.map(({ id, href, count }) => (
          <li key={id} className="min-w-0">
            <Link href={href} className="flex h-full items-center gap-3 rounded-xl p-2 outline-none hover:bg-background-secondary-hover focus-visible:ring-2 focus-visible:ring-border-focus-ring lg:flex-col lg:gap-2 lg:text-center">
              <Image src={`/landing/${id}.webp`} width={64} height={64} alt=""
                className="size-14 shrink-0 rounded-full object-cover object-top lg:size-16" />
              <div className="min-w-0">
                <p className="text-headline-medium text-text-primary">{identity(`${id}.name`)}</p>
                <p className="text-body-2-regular text-text-primary/80">{identity(`${id}.role`)}</p>
              </div>
              <span className="ms-auto max-w-[34%] text-end text-body-2-medium text-button-ghost-foreground lg:ms-0 lg:mt-auto lg:max-w-full lg:text-center">
                {count === undefined ? "…" : count === null ? t("unavailable") : t(`aiTeam.${id}`, { n: count })}
              </span>
              <RiArrowRightSLine aria-hidden className="size-4 shrink-0 text-foreground-icon-secondary rtl:rotate-180 lg:hidden" />
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
