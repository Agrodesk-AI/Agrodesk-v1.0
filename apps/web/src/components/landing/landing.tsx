"use client";

import Image from "next/image";
import Link from "next/link";
import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import {
  RiArrowDownLine, RiArrowRightLine, RiArrowRightUpLine, RiCheckLine,
  RiGlobalLine, RiPlayCircleLine, RiAddLine,
} from "@remixicon/react";
import { Appearance } from "@/components/appearance";
import { Button, ButtonLink } from "@/components/base/buttons/button";
import { authStore, decodePrincipal, homeFor } from "@/lib/auth";
import { LOCALES, LOCALE_LABELS, useLocaleCtx } from "@/lib/i18n/provider";
import { GuidedDemo, agents, Portrait } from "./demo";
import "./landing.css";

type Page = "home" | "farmers" | "dealers";

function Brand() {
  const t = useTranslations("app");
  return (
    <Link href="/" className="inline-flex min-h-12 items-center gap-2 rounded-md text-title-2-semibold sm:text-title-1-semibold">
      <Image src="/stitch/mark.webp" alt="" width={36} height={36} className="rounded-xl" />{t("name")}
    </Link>
  );
}

function Preferences() {
  const t = useTranslations("landing");
  const { locale, setLocale } = useLocaleCtx();
  return (
    <>
      <Button variant="ghost" popoverTarget="public-preferences" aria-label={t("preferences")}
        leadingIcon={RiGlobalLine} className="glass-control h-12 min-w-12 rounded-full">
        <span className="hidden sm:inline">{LOCALE_LABELS[locale]}</span>
      </Button>
      <div id="public-preferences" popover="auto"
        className="fixed inset-auto end-4 top-20 m-0 rounded-3xl border border-border-button-default bg-background-primary-default p-4 text-text-primary shadow-xl sm:end-16">
        {LOCALES.map((lang) => (
          <Button key={lang} lang={lang} variant="ghost" aria-pressed={locale === lang}
            trailingIcon={locale === lang ? RiCheckLine : undefined}
            onClick={() => setLocale(lang)}
            className="flex min-h-12 w-full justify-between rounded-xl bg-transparent text-text-primary hover:bg-background-secondary-hover">
            {LOCALE_LABELS[lang]}
          </Button>
        ))}
        <div className="mt-2 border-t border-separator-border pt-4"><Appearance /></div>
      </div>
    </>
  );
}

function Header() {
  const t = useTranslations("landing");
  const [destination, setDestination] = useState("/login");
  useEffect(() => {
    const user = decodePrincipal(authStore.access);
    if (user && user.exp > Date.now() / 1000) {
      setDestination(user.role === "owner" && user.kind === "staff" ? "/dashboard" : homeFor(user.kind, user.role));
    }
  }, []);
  return (
    <header className="landing-width flex items-center justify-between gap-1 py-4 md:py-6">
      <Brand />
      <nav className="workspace-nav hidden gap-1 px-2 lg:flex">
        <Link className="rounded-full px-4" href="/farmers">{t("forFarmers")}</Link>
        <Link className="rounded-full px-4" href="/dealers">{t("forDealers")}</Link>
        <a className="rounded-full px-4" href="#questions">{t("faq")}</a>
      </nav>
      <div className="flex items-center gap-1 md:gap-4">
        <Preferences />
        {destination === "/login" && <Link className="hidden min-h-12 items-center sm:inline-flex" href="/login">{t("signIn")}</Link>}
        <ButtonLink href={destination} trailingIcon={RiArrowRightUpLine} variant="ghost"
          className="glass-control h-12 rounded-full border border-text-white/60 sm:px-4">
          {t("dashboard")}
        </ButtonLink>
      </div>
    </header>
  );
}

function Actions({ page }: { page: Page }) {
  const t = useTranslations("landing");
  const home = page === "home";
  return (
    <div className="flex flex-col gap-3 sm:flex-row sm:flex-wrap">
      <ButtonLink href={home ? "/farmers" : "#demo"} variant="ghost"
        trailingIcon={home ? RiArrowRightLine : RiPlayCircleLine}
        className="hero-button hero-primary">
        {home ? t("farmer") : t(page + ".try")}
      </ButtonLink>
      <ButtonLink href={home ? "/dealers" : page === "dealers" ? "/signup?role=dealer" : "/signup?role=farmer"}
        variant="ghost" trailingIcon={RiArrowRightLine} className="hero-button hero-secondary">
        {home ? t("dealer") : t("register")}
      </ButtonLink>
    </div>
  );
}

function Story() {
  const t = useTranslations("landing");
  return (
    <section id="story" className="landing-width py-16 md:py-24">
      <h2 className="editorial-section">{t("story")}</h2>
      <div className="mt-10 grid gap-6 md:grid-cols-2 md:gap-12">
        {(["farmers", "dealers"] as const).map((role) => (
          <Link key={role} href={"/" + role} className="story-panel group relative isolate flex min-h-96 items-end overflow-hidden rounded-3xl bg-overlay p-6 text-text-white md:p-9">
            <Image fill src={"/landing/" + role + ".webp"} alt="" unoptimized
              className="absolute -z-20 object-cover object-[72%_center] motion-safe:transition-transform motion-safe:duration-700 motion-safe:group-hover:scale-105" />
            <div>
              <h3 className="flex items-center gap-3 text-title-1-semibold">{t(role + ".label")} <RiArrowRightLine aria-hidden /></h3>
              <p className="mt-2 max-w-sm text-headline-regular">{t(role + ".intro")}</p>
            </div>
          </Link>
        ))}
      </div>
      <h2 className="editorial-section mt-20">{t("team")}</h2>
      <div className="mt-8 grid grid-cols-2 gap-4 md:grid-cols-3 lg:grid-cols-6">
        {agents.map((agent) => (
          <Link key={agent} href={agent === "kisan" ? "/farmers#demo" : "/dealers?agent="+agent+"#demo"}
            className="story-panel group rounded-3xl">
            <Portrait agent={agent} />
            <h3 className="mt-3 flex items-center gap-1 text-title-2-medium">{t(agent+".name")}<RiArrowRightUpLine className="size-4" aria-hidden /></h3>
            <p className="text-body-regular text-text-secondary">{t(agent+".role")}</p>
          </Link>
        ))}
      </div>
    </section>
  );
}

export function Landing({ page }: { page: Page }) {
  const t = useTranslations("landing");
  const home = page === "home";
  const questions = home ? ["language", "access", "privacy"] :
    page === "farmers" ? ["farm", "privacy", "language"] : ["setup", "invite", "review"];
  return (
    <main className="landing bg-background-full text-text-primary" data-scene={page}>
      <Header />
      <section className="hero landing-width relative isolate flex flex-col overflow-hidden bg-overlay text-text-white">
        <Image src={home ? "/stitch/sunrise.webp" : "/landing/" + page + ".webp"} alt="" fill priority unoptimized className="hero-photo -z-20 object-cover" />
        {page !== "home" && <Image src={page === "farmers" ? "/stitch/kisan.webp" : "/stitch/riva.webp"} alt="" width={280} height={320}
          className="absolute end-8 top-1/2 hidden w-1/4 -translate-y-1/2 rounded-3xl object-cover lg:block" />}
        <div className="landing-width hero-copy flex flex-1 flex-col justify-center">
          <h1 className="editorial-hero">{t(page+".first")}<br />{t(page+".second")}</h1>
          <p className="mt-5 max-w-md text-headline-regular md:text-title-2-regular">{t(page+".intro")}</p>
          <div className="mt-8"><Actions page={page} /></div>
        </div>
        <a href={home ? "#story" : "#demo"} className="landing-width flex min-h-12 items-center gap-3 pb-6 text-body-medium">
          <RiArrowDownLine aria-hidden className="size-5" />{home ? t("scroll") : t("demo")}
        </a>
      </section>
      {home ? <Story /> : <GuidedDemo page={page} />}
      <section id="questions" className="landing-width grid items-start gap-6 border-t border-separator-border py-16 md:grid-cols-2">
        <h2 className="editorial-section">{t("questions")}</h2>
        <div>
          {questions.map(key => (
            <details key={key} className="group border-b border-separator-border py-2">
              <summary className="flex min-h-12 cursor-pointer items-center justify-between gap-4 text-headline-medium">
                {t("questionsList."+key+".q")}<RiAddLine aria-hidden className="size-5 shrink-0 group-open:rotate-45" />
              </summary>
              <p className="pb-4 text-headline-regular text-text-secondary">{t("questionsList."+key+".a")}</p>
            </details>
          ))}
        </div>
      </section>
      <footer className="border-t border-separator-border">
        <div className="landing-width flex flex-wrap items-center justify-between gap-4 py-8">
          <Brand />
          <nav className="flex flex-wrap gap-x-6 text-body-medium">
            <Link href="/farmers">{t("forFarmers")}</Link>
            <Link href="/dealers">{t("forDealers")}</Link>
            <Link href="/login">{t("signIn")}</Link>
          </nav>
        </div>
      </footer>
    </main>
  );
}
