"use client";

import { useTranslations } from "next-intl";
import { MessageCircle } from "lucide-react";
import { Card } from "@/components/ui/card";

export default function ChatPage() {
  const t = useTranslations("farm");

  return (
    <div className="mx-auto max-w-lg px-4 py-8 text-center">
      <MessageCircle className="mx-auto mb-4 h-12 w-12 text-emerald-600 dark:text-emerald-400" />
      <h1 className="text-xl font-semibold">{t("kisanMitraTitle")}</h1>
      <p className="mt-2 text-sm text-muted-foreground">
        {t("kisanMitraBody")}
      </p>
      <Card className="mt-6 p-6 text-muted-foreground text-sm">
        Coming soon — Kisan Mitra AI chat will be available here.
      </Card>
    </div>
  );
}
