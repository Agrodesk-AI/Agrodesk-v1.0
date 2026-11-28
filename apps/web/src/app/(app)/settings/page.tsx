"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { Settings } from "lucide-react";
import { authStore, decodePrincipal } from "@/lib/auth";
import { Chip } from "@/components/ui/chip";
import { ActivitySection } from "@/components/settings/activity";
import { AreasSection } from "@/components/settings/areas";
import { BusinessSection } from "@/components/settings/business";
import { TeamSection } from "@/components/settings/team";

type Tab = "team" | "business" | "areas" | "activity";
const TABS: Tab[] = ["team", "business", "areas", "activity"];

export default function SettingsPage() {
  const t = useTranslations("settings");
  const [tab, setTab] = useState<Tab>("team");
  if (decodePrincipal(authStore.access)?.role !== "owner") {
    return <p className="text-danger">{t("ownerOnly")}</p>;
  }
  return (
    <div className="space-y-4 pb-4">
      <h1 className="flex items-center gap-2 text-xl font-semibold">
        <Settings className="h-5 w-5" /> {t("title")}
      </h1>
      <div className="flex flex-wrap gap-2">
        {TABS.map((x) => (
          <Chip key={x} active={tab === x} onClick={() => setTab(x)} testId={`tab-${x}`}>
            {t(`tab.${x}`)}
          </Chip>
        ))}
      </div>
      {tab === "team" && <TeamSection />}
      {tab === "business" && <BusinessSection />}
      {tab === "areas" && <AreasSection />}
      {tab === "activity" && <ActivitySection />}
    </div>
  );
}
