"use client";

import { EmptyState } from "@/components/ui/empty";
import { ErrorState, LoadingSkeleton } from "@/components/ui/screen-state";
import { useEffect, useState } from "react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import { Plus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { PostCard } from "@/components/post-card";
import { apiJson } from "@/lib/api";
import { TABS, type Feed, type Post, type Tab } from "@/lib/community";
import { cn } from "@/lib/utils";

export default function CommunityPage() {
  const t = useTranslations("community");
  const [tab, setTab] = useState<Tab>("all");
  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-semibold">{t("title")}</h1>
        <Link href="/farm/community/new">
          <Button size="sm" data-testid="new-post"><Plus className="h-4 w-4" /> {t("newPost")}</Button>
        </Link>
      </div>
      <div className="flex gap-2 overflow-x-auto pb-1">
        {TABS.map((x) => (
          <button
            key={x}
            aria-pressed={tab === x}
            onClick={() => setTab(x)}
            className={cn(
              "shrink-0 rounded-full border px-3 py-1 text-sm",
              tab === x ? "border-primary bg-primary/10 text-primary" : "border-border text-muted",
            )}
          >
            {t(`tab.${x}`)}
          </button>
        ))}
      </div>
      <CommunityFeed key={tab} tab={tab} />
    </div>
  );
}

function CommunityFeed({ tab }: { tab: Tab }) {
  const t = useTranslations("community");
  const [items, setItems] = useState<Post[] | null>(null);
  const [page, setPage] = useState(1);
  const [hasMore, setHasMore] = useState(false);
  const [loadFailed, setLoadFailed] = useState(false);
  const [loadAttempt, setLoadAttempt] = useState(0);
  const [moreFailed, setMoreFailed] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);

  useEffect(() => {
    let live = true;
    setItems(null);
    setPage(1);
    setLoadFailed(false);
    setMoreFailed(false);
    apiJson.get<Feed>(`/v1/community/feed?tab=${tab}&page=1`).then((f) => {
      if (!live) return;
      setItems(f.items);
      setHasMore(f.has_more);
    }).catch(() => { if (live) setLoadFailed(true); });
    return () => {
      live = false;
    };
  }, [tab, loadAttempt]);

  async function more() {
    if (loadingMore) return;
    setLoadingMore(true);
    setMoreFailed(false);
    try {
      const f = await apiJson.get<Feed>(`/v1/community/feed?tab=${tab}&page=${page + 1}`);
      setItems((cur) => [...(cur ?? []), ...f.items]);
      setPage(page + 1);
      setHasMore(f.has_more);
    } catch {
      setMoreFailed(true);
    } finally {
      setLoadingMore(false);
    }
  }

  return (
    <>
      {loadFailed ? <ErrorState onRetry={() => setLoadAttempt((n) => n + 1)} /> : items === null ? <LoadingSkeleton /> : items.length === 0 ? (
        <EmptyState title={t("empty")} />
      ) : (
        <div className="space-y-2" data-testid="feed">
          {items.map((p) => <PostCard key={p.id} post={p} />)}
          {hasMore && <Button variant="outline" className="w-full" onClick={more} disabled={loadingMore || moreFailed}>{t("more")}</Button>}
        </div>
      )}
      {moreFailed && <ErrorState onRetry={more} />}
    </>
  );
}
