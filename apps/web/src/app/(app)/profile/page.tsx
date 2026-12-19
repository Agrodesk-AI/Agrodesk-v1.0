"use client";

import { ErrorState, LoadingSkeleton } from "@/components/ui/screen-state";
import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { ChevronRight, Settings, Tractor } from "lucide-react";
import { apiJson } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ProfileSwitcher } from "@/components/profile-switcher";
import { authStore } from "@/lib/auth";
import { fmtPhone } from "@/lib/dates";
import { LOCALES, LOCALE_LABELS, useLocaleCtx, type Locale } from "@/lib/i18n/provider";
import { cn } from "@/lib/utils";
import type { Me } from "@/lib/types";

export default function ProfilePage() {
  const t = useTranslations("profile");
  const common = useTranslations("common");
  const router = useRouter();
  const [me, setMe] = useState<Me | null>(null);
  const { locale, setLocale } = useLocaleCtx();

  const [loadFailed, setLoadFailed] = useState(false);
  const load = useCallback(() => {
    setLoadFailed(false);
    void apiJson.get<Me>("/v1/me").then(setMe).catch(() => setLoadFailed(true));
  }, []);
  useEffect(load, [load]);

  function logout() { authStore.clear(); router.replace("/login"); }

  if (loadFailed) return <ErrorState onRetry={load} />;

  return (
    <>
      <h1 className="mb-3 text-xl font-semibold">{t("title")}</h1>
      {me ? (
        <Card className="space-y-3">
          <p className="text-lg font-medium">{me.name}</p>
          <p className="text-sm text-muted">{fmtPhone(me.phone)}</p>
          <p className="text-sm">
            <span className="text-muted">{common("role")}: </span>{me.role}
          </p>
          <div className="space-y-1">
            <p className="text-xs text-muted">{t("language")}</p>
            <div className="flex flex-wrap gap-2">
              {LOCALES.map((l) => (
                <button
                  key={l}
                  onClick={() => setLocale(l as Locale)}
                  className={cn(
                    "rounded-full border px-3 py-1 text-sm",
                    locale === l ? "border-primary bg-primary/10 text-primary" : "border-border text-muted",
                  )}
                >
                  {LOCALE_LABELS[l as Locale]}
                </button>
              ))}
            </div>
          </div>
          {["owner", "sales"].includes(me.role) && (
            <Link href="/stock" data-testid="stock-link"
              className="flex items-center justify-between rounded-xl border border-border px-3 py-3 text-sm hover:bg-subtle">
              <span className="flex items-center gap-2"><Tractor className="h-4 w-4" /> {t("usedStock")}</span>
              <ChevronRight className="h-4 w-4 text-muted" />
            </Link>
          )}
          {me.role === "owner" && (
            <Link href="/settings" data-testid="settings-link"
              className="flex items-center justify-between rounded-xl border border-border px-3 py-3 text-sm hover:bg-subtle">
              <span className="flex items-center gap-2"><Settings className="h-4 w-4" /> {t("dealerSettings")}</span>
              <ChevronRight className="h-4 w-4 text-muted" />
            </Link>
          )}
          <ProfileSwitcher />
          <Button variant="outline" onClick={logout} className="mt-3 w-full">{common("signOut")}</Button>
          {me && (
            <Button variant="ghost" className="w-full" data-testid="sign-out-all"
              onClick={async () => {
                if (!window.confirm(t("signOutAllConfirm"))) return;
                try { await apiJson.post("/v1/auth/sign-out-all", {}); } catch { /* token already dead */ }
                logout();
              }}>
              {t("signOutAll")}
            </Button>
          )}
        </Card>
      ) : (
        <LoadingSkeleton />
      )}
    </>
  );
}
