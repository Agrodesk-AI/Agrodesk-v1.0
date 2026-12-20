"use client";

import { ErrorState, LoadingSkeleton } from "@/components/ui/screen-state";
import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import { Bot, Clock, Hand, Headset, MessagesSquare, UserCheck } from "lucide-react";
import { apiJson, ApiError } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { ButtonLink } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Chip } from "@/components/ui/chip";
import { Empty } from "@/components/ui/empty";
import { fmtDateTime } from "@/lib/dates";
import { reasonText } from "@/lib/inbox";
import { useInboxWs } from "@/lib/use-inbox-ws";
import type { InboxThreadSummary } from "@/lib/types";

type View = "needs_human" | "all";

function ThreadRow({ th }: { th: InboxThreadSummary }) {
  const t = useTranslations("inbox");
  const last = th.last_message;
  return (
    <Link href={`/inbox/${th.customer_id}`} data-testid="inbox-thread">
      <Card className="space-y-1.5 p-3 hover:border-primary">
        <div className="flex items-start justify-between gap-2">
          <p className="font-medium">{th.customer_name}</p>
          <span className="shrink-0 text-xs text-muted">{last ? fmtDateTime(last.at) : ""}</span>
        </div>
        {last && (
          <p className="line-clamp-2 text-sm text-muted">
            <span className="font-medium text-text">{t(`author.${last.author}`)}: </span>
            {last.text || (last.media_kind ? t(`media.${last.media_kind}`) : "")}
          </p>
        )}
        <div className="flex flex-wrap items-center gap-1.5">
          {th.needs_human ? (
            <Badge tone="hot"><Hand className="mr-1 inline h-3 w-3" />{t("humanOwned")}</Badge>
          ) : (
            <Badge tone="primary"><Bot className="mr-1 inline h-3 w-3" />{t("rivaOwned")}</Badge>
          )}
          {th.needs_human && th.handoff_reason && (
            <Badge>{reasonText(t, th.handoff_reason)}</Badge>
          )}
          {th.owner_user_name && (
            <Badge tone="primary"><UserCheck className="mr-1 inline h-3 w-3" />{th.owner_user_name}</Badge>
          )}
          {th.opted_out ? (
            <Badge tone="dead">{t("optedOut")}</Badge>
          ) : !th.window_open ? (
            <Badge tone="dead"><Clock className="mr-1 inline h-3 w-3" />{t("windowClosed")}</Badge>
          ) : null}
        </div>
      </Card>
    </Link>
  );
}

export default function InboxPage() {
  const t = useTranslations("inbox");
  const st = useTranslations("support");
  const [view, setView] = useState<View>("needs_human");
  const [rows, setRows] = useState<InboxThreadSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      setRows(await apiJson.get<InboxThreadSummary[]>(`/v1/inbox?view=${view}`));
    } catch (e) {
      setError(e instanceof ApiError && e.status === 403 ? t("noAccess") : t("loadFailed"));
    }
  }, [view, t]);

  useEffect(() => {
    setRows(null);
    load();
    const id = window.setInterval(load, 60_000); // fallback if WS disconnects
    return () => window.clearInterval(id);
  }, [load]);

  // Real-time push from WS replaces the aggressive 30s poll
  useInboxWs(load);

  if (error) return <ErrorState message={error} onRetry={load} />;

  return (
    <div className="space-y-4 pb-4">
      <header className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h1 className="flex items-center gap-2 text-xl font-semibold">
            <MessagesSquare className="h-5 w-5" /> {t("title")}
          </h1>
          <p className="text-sm text-muted">{t("subtitle")}</p>
        </div>
        <ButtonLink href="/support" size="sm" variant="outline" data-testid="open-support-inbox">
          <Headset className="h-4 w-4" /> {st("openSupport")}
        </ButtonLink>
      </header>
      <div className="flex gap-2">
        {(["needs_human", "all"] as View[]).map((v) => (
          <Chip key={v} active={view === v} onClick={() => setView(v)}>{t(`view.${v}`)}</Chip>
        ))}
      </div>
      {rows === null && <LoadingSkeleton />}
      {rows && rows.length === 0 && (
        <Empty
          title={view === "needs_human" ? t("emptyHuman") : t("emptyAll")}
          body={view === "needs_human" ? t("emptyHumanBody") : t("emptyAllBody")}
        />
      )}
      {rows && rows.length > 0 && (
        <div className="space-y-2">{rows.map((th) => <ThreadRow key={th.customer_id} th={th} />)}</div>
      )}
    </div>
  );
}
