"use client";

import Image from "next/image";
import Link from "next/link";
import { useTranslations } from "next-intl";
import { RiArrowRightLine } from "@remixicon/react";
import { Appearance } from "@/components/appearance";
import { Button } from "@/components/base/buttons/button";
import { Input } from "@/components/ui/input";
import { LOCALES, LOCALE_LABELS, useLocaleCtx } from "@/lib/i18n/provider";
import { cx } from "@/utils/cx";
import type { ComponentProps, ReactNode } from "react";

export type Role = "farmer" | "dealer";
export function Frame({ role, children }: { role: Role; children: ReactNode }) {
  const app = useTranslations("app");
  const t = useTranslations("landing");
  const { locale, setLocale } = useLocaleCtx();
  const scene = role === "dealer" ? "dealers" : "farmers";
  return (
    <main className="min-h-dvh bg-background-full text-text-primary lg:grid lg:grid-cols-2 lg:gap-5 lg:p-5">
      <aside className="relative isolate flex h-32 flex-col justify-between overflow-hidden bg-overlay p-5 text-text-white lg:sticky lg:top-5 lg:h-[calc(100dvh-2.5rem)] lg:rounded-3xl lg:p-12">
        <Image
          fill
          unoptimized
          priority
          src={"/landing/" + scene + ".webp"}
          alt=""
          className="-z-20 object-cover object-[70%_30%]"
        />
        <div className="absolute inset-0 -z-10 bg-linear-to-t from-overlay via-transparent to-overlay/40" />
        <Link
          href="/"
          className="flex min-h-12 w-fit items-center gap-2 text-title-1-semibold"
        >
          <Image src="/stitch/mark.webp" width={36} height={36} alt="" className="rounded-xl" />
          {app("name")}
        </Link>
        <div>
          <p className="text-headline-medium">{t(scene + ".label")}</p>
          <p className="mt-4 hidden font-serif text-display-1-medium lg:block">
            {t(scene + ".first")}
            <br />
            {t(scene + ".second")}
          </p>
        </div>
      </aside>
      <section className="mx-auto flex w-full min-w-0 max-w-lg flex-col px-5 pb-8 lg:px-8">
        <div className="flex flex-wrap items-center justify-between gap-2 py-4">
          <div className="flex gap-1">
            {LOCALES.map((l) => (
              <Button
                key={l}
                variant={l === locale ? "ghost" : "secondary"}
                aria-pressed={l === locale}
                lang={l}
                onClick={() => setLocale(l)}
                className="min-h-11 rounded-xl px-1"
              >
                {LOCALE_LABELS[l]}
              </Button>
            ))}
          </div>
          <Appearance />
        </div>
        <div className="my-auto space-y-5 rounded-3xl border border-border-button-default bg-background-primary-default p-5 shadow-md sm:p-8">{children}</div>
      </section>
    </main>
  );
}

export function Heading({ title, hint }: { title: string; hint?: string }) {
  return (
    <div className="space-y-2">
      <h1 className="text-display-4-medium sm:text-display-3-medium">
        {title}
      </h1>
      {hint && (
        <p className="text-headline-regular text-text-secondary">{hint}</p>
      )}
    </div>
  );
}

export function Field({
  label,
  ...props
}: ComponentProps<typeof Input> & { label: string }) {
  return (
    <label className="block space-y-2 text-headline-medium">
      <span>{label}</span>
      <Input
        {...props}
        className={cx(
          "h-14 min-w-0 border-border-button-default bg-background-primary-default text-headline-regular text-text-primary focus-visible:ring-2 focus-visible:ring-border-focus-ring",
          props.className,
        )}
      />
    </label>
  );
}

export function Next({ children, ...props }: ComponentProps<"button">) {
  return (
    <Button
      type="submit"
      variant="primary"
      trailingIcon={RiArrowRightLine}
      className="min-h-14 w-full rounded-full"
      {...props}
    >
      {children}
    </Button>
  );
}

export function Problem({ message }: { message: string }) {
  return message ? (
    <p role="alert" className="text-body-medium text-text-error-primary">
      {message}
    </p>
  ) : null;
}
