import Image from "next/image";
import type { ReactNode } from "react";
import { useTranslations } from "next-intl";

export function WorkspaceTitle({ assistant, children }: {
  assistant: "riva" | "neel" | "kabir" | "naira" | "mira" | "kisan";
  children: ReactNode;
}) {
  const t = useTranslations("landing");
  return (
    <div className="flex min-w-0 items-center gap-3">
      <Image src={`/stitch/${assistant}.webp`} alt="" width={56} height={56}
        className="size-12 shrink-0 rounded-2xl object-cover sm:size-14" />
      <div className="min-w-0">
        <h1 className="text-title-2-semibold text-text-primary">{children}</h1>
        <p className="text-caption-1-semibold text-text-secondary">{t(`${assistant}.name`)} · {t(`${assistant}.role`)}</p>
      </div>
    </div>
  );
}
