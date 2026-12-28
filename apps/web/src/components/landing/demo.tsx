"use client";

import Image from "next/image";
import { useEffect, useState } from "react";
import { useTranslations } from "next-intl";
import { RiArrowRightLine, RiRestartLine } from "@remixicon/react";
import { Button, ButtonLink } from "@/components/base/buttons/button";

const dealers = ["riva", "neel", "kabir", "naira", "mira"] as const;
export const agents = ["kisan", ...dealers] as const;
type Agent = typeof agents[number];

export function Portrait({ agent }: { agent: Agent }) {
  return (
    <div className="relative aspect-[3/4] overflow-hidden rounded-3xl bg-background-secondary-default">
      <Image src={"/landing/" + agent + ".webp"} alt="" fill unoptimized
        className="object-cover motion-safe:transition-transform motion-safe:duration-500 motion-safe:group-hover:scale-105" />
    </div>
  );
}

export function GuidedDemo({ page }: { page: "farmers" | "dealers" }) {
  const t = useTranslations("landing");
  const farmer = page === "farmers";
  const [agent, setAgent] = useState<Agent>(farmer ? "kisan" : "riva");
  const [reply, setReply] = useState<"left" | "right" | null>(null);
  const [ready, setReady] = useState(false);
  useEffect(() => {
    setReady(true);
    if (farmer) return;
    const requested = new URLSearchParams(window.location.search).get("agent");
    const match = dealers.find(name => name === requested);
    if (match) setAgent(match);
  }, [farmer]);

  return (
    <section id="demo" className="landing-width py-16 md:py-24">
      <div className="mb-8 flex flex-wrap items-center justify-between gap-4">
        <h2 className="editorial-section">{t(page+".demoTitle")}</h2>
        <a className="inline-flex min-h-12 items-center gap-2 text-headline-medium" href={farmer ? "/login?role=farmer" : "/login?role=dealer"}>
          {t(page+".start")} <RiArrowRightLine aria-hidden className="size-5" />
        </a>
      </div>
      {!farmer && (
        <div className="mb-6 flex flex-wrap gap-2" role="group" aria-label={t("team")}>
          {dealers.map(name => (
            <Button key={name} variant={name === agent ? "ghost" : "secondary"} aria-pressed={name === agent}
              onClick={() => { setAgent(name); setReply(null); }} className="min-h-12 rounded-full px-3">
              {t(name+".name")}
            </Button>
          ))}
        </div>
      )}
      <div className="story-panel grid items-center gap-6 rounded-3xl border border-border-button-default bg-background-secondary-default p-5 md:grid-cols-3 md:gap-12 md:p-8">
        <div className="flex items-center gap-4 md:block">
          <div className="w-20 shrink-0 md:w-full"><Portrait agent={agent} /></div>
          <div className="md:mt-4">
            <h3 className="text-title-1-semibold">{t(agent+".name")}</h3>
            <p className="text-body-regular text-text-secondary">{t(agent+".role")}</p>
          </div>
        </div>
        <div className="min-w-0 space-y-5 md:col-span-2">
          <p className="text-body-medium text-text-secondary">{t("sample")}</p>
          <div className="space-y-4" aria-live="polite">
            <p className="w-fit max-w-xl rounded-3xl rounded-es-md bg-background-primary-default p-5 text-headline-regular">{t(agent+".question")}</p>
            {reply && <>
              <p className="ms-auto w-fit rounded-3xl rounded-ee-md bg-button-ghost-background p-4 text-headline-medium text-button-ghost-foreground">{t(agent+"."+reply)}</p>
              <p className="w-fit max-w-xl rounded-3xl rounded-es-md bg-background-primary-default p-5 text-headline-regular">{t(agent+"."+reply+"Answer")}</p>
            </>}
          </div>
          <div className="flex flex-wrap gap-3">
            {reply ? (
              <>
                <Button variant="secondary" leadingIcon={RiRestartLine} onClick={() => setReply(null)} className="min-h-12 rounded-full">{t("replay")}</Button>
                {farmer && <ButtonLink variant="ghost" href="/browse" trailingIcon={RiArrowRightLine} className="min-h-12 rounded-full">{t("browse")}</ButtonLink>}
              </>
            ) : (["left","right"] as const).map(option => (
              <Button key={option} disabled={!ready} variant="secondary" trailingIcon={RiArrowRightLine} onClick={() => setReply(option)}
                className="demo-choice h-auto min-h-12 max-w-full whitespace-normal rounded-3xl px-4 text-start">
                {t(agent+"."+option)}
              </Button>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
