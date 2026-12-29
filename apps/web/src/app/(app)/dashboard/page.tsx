"use client";

import { ErrorState, LoadingSkeleton } from "@/components/ui/screen-state";
import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { AiTeam } from "./ai-team";
import { useLocale, useTranslations } from "next-intl";
import { AlertTriangle, BarChart3, CheckCircle2, Clock, Eye, IndianRupee, MessageCircle, MessagesSquare, RefreshCw, Tractor, Wrench } from "lucide-react";
import { apiJson, ApiError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { fmtDateTime, fmtTime, useRelativeTime } from "@/lib/dates";
import { cx } from "@/utils/cx";
import { ButtonLink } from "@/components/base/buttons/button";
import { RiAddLine, RiArrowRightSLine } from "@remixicon/react";

import { Chip } from "@/components/ui/chip";
import { PieChart } from "lucide-react";
import type { ConversionFunnel, Dashboard, BriefSettings, BriefPreview, DuesSummary, ServiceJob, SourceBreakdown, StockSummary } from "@/lib/types";

function Tile({
  label,
  value,
  sub,
  tone,
  testId,
}: {
  label: string;
  value: number;
  sub?: string;
  tone?: "danger";
  testId: string;
}) {
  return (
    <div className="min-w-0 space-y-1 rounded-3xl border border-border-button-default bg-background-primary-default p-4" data-testid={testId}>
      <p className="text-body-2-regular text-text-secondary">{label}</p>
      <p className="flex items-center gap-1.5 text-title-1-medium tabular-nums">
        {tone === "danger" && value > 0 && (
          <AlertTriangle className="h-5 w-5 text-danger" aria-hidden />
        )}
        {value}
      </p>
      {sub && <p className="text-body-2-regular text-text-secondary">{sub}</p>}
    </div>
  );
}

/** Open leads by stage: one series, one hue, value labelled on each row. */
function Pipeline({ rows }: { rows: Dashboard["pipeline"] }) {
  const stage = useTranslations("stage");
  const max = Math.max(1, ...rows.map((r) => r.count));
  return (
    <ul className="space-y-2" aria-label="pipeline">
      {rows.map((r) => (
        <li
          key={r.stage}
          className="grid grid-cols-[7.5rem_1fr_2rem] items-center gap-2 text-sm"
          title={`${stage(r.stage)}: ${r.count}`}
        >
          <span className="truncate text-muted">{stage(r.stage)}</span>
          <span className="h-3 rounded-full bg-background-tertiary-default">
            <span
              className="block h-3 rounded-full bg-accent-500"
              style={{ width: r.count ? `${Math.max(4, (r.count / max) * 100)}%` : 0 }}
            />
          </span>
          <span className="text-right tabular-nums">{r.count}</span>
        </li>
      ))}
    </ul>
  );
}

const PERIODS = ["7", "30", "90", "all"] as const;

/** Lead conversion funnel with period selector. */
function FunnelCard() {
  const t = useTranslations("dashboard");
  const stage = useTranslations("stage");
  const [period, setPeriod] = useState<string>("30");
  const [funnel, setFunnel] = useState<ConversionFunnel | null>(null);

  useEffect(() => {
    apiJson
      .get<ConversionFunnel>(`/v1/dealer/analytics/funnel?period=${period}`)
      .then(setFunnel)
      .catch(() => {});
  }, [period]);

  const max = funnel ? Math.max(1, ...funnel.stages.map((s) => s.count)) : 1;

  return (
    <Card className="min-w-0 space-y-3 rounded-3xl border-border-button-default bg-background-primary-default" data-testid="funnel-card">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="flex items-center gap-2 text-title-3-semibold">
          <BarChart3 className="h-4 w-4" /> {t("funnelTitle")}
        </h2>
        <div className="flex gap-1">
          {PERIODS.map((p) => (
            <Chip key={p} active={period === p} onClick={() => setPeriod(p)}>
              {p === "all" ? t("allTime") : t("days", { n: p })}
            </Chip>
          ))}
        </div>
      </div>
      {funnel && (
        <>
          <ul className="space-y-1.5" aria-label="funnel">
            {funnel.stages.map((s) => (
              <li key={s.stage}
                className="grid grid-cols-[7rem_1fr_2rem] items-center gap-2 text-sm">
                <span className="truncate text-muted">{stage(s.stage)}</span>
                <span className="h-3 rounded-full bg-background-tertiary-default">
                  <span className="block h-3 rounded-full bg-accent-500"
                    style={{ width: s.count ? `${Math.max(4, (s.count / max) * 100)}%` : 0 }} />
                </span>
                <span className="text-right tabular-nums">{s.count}</span>
              </li>
            ))}
          </ul>
          <div className="flex flex-wrap gap-4 text-sm">
            <span>
              <span className="text-muted">{t("total")}: </span>
              <span className="font-medium">{funnel.total}</span>
            </span>
            {funnel.win_rate !== null && (
              <span>
                <span className="text-muted">{t("winRate")}: </span>
                <span className="font-medium">{Math.round(funnel.win_rate * 100)}%</span>
              </span>
            )}
            {funnel.avg_days_to_close !== null && (
              <span>
                <span className="text-muted">{t("avgClose")}: </span>
                <span className="font-medium">{funnel.avg_days_to_close}d</span>
              </span>
            )}
          </div>
        </>
      )}
    </Card>
  );
}

/** Lead source breakdown with period selector. */
function SourceCard() {
  const t = useTranslations("dashboard");
  const source = useTranslations("source");
  const [period, setPeriod] = useState<string>("30");
  const [data, setData] = useState<SourceBreakdown | null>(null);

  useEffect(() => {
    apiJson
      .get<SourceBreakdown>(`/v1/dealer/analytics/sources?period=${period}`)
      .then(setData)
      .catch(() => {});
  }, [period]);

  const max = data ? Math.max(1, ...data.sources.map((s) => s.count)) : 1;

  return (
    <Card className="min-w-0 space-y-3 rounded-3xl border-border-button-default bg-background-primary-default" data-testid="source-card">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="flex items-center gap-2 text-title-3-semibold">
          <PieChart className="h-4 w-4" /> {t("sourceTitle")}
        </h2>
        <div className="flex gap-1">
          {PERIODS.map((p) => (
            <Chip key={p} active={period === p} onClick={() => setPeriod(p)}>
              {p === "all" ? t("allTime") : t("days", { n: p })}
            </Chip>
          ))}
        </div>
      </div>
      {data && (
        <>
          <ul className="space-y-1.5" aria-label="sources">
            {data.sources.map((s) => (
              <li key={s.source}
                className="grid grid-cols-[7rem_1fr_2rem] items-center gap-2 text-sm">
                <span className="truncate text-muted">{source(s.source)}</span>
                <span className="h-3 rounded-full bg-background-tertiary-default">
                  <span className="block h-3 rounded-full bg-accent-500"
                    style={{ width: s.count ? `${Math.max(4, (s.count / max) * 100)}%` : 0 }} />
                </span>
                <span className="text-right tabular-nums">{s.count}</span>
              </li>
            ))}
          </ul>
          <div className="flex flex-wrap gap-4 text-sm">
            <span>
              <span className="text-muted">{t("total")}: </span>
              <span className="font-medium">{data.total}</span>
            </span>
            {data.top_source && (
              <span>
                <span className="text-muted">{t("topSource")}: </span>
                <span className="font-medium">{source(data.top_source)}</span>
              </span>
            )}
          </div>
        </>
      )}
    </Card>
  );
}

function useRupees() {
  const locale = useLocale();
  return new Intl.NumberFormat(locale + "-IN", {
    style: "currency", currency: "INR", maximumFractionDigits: 0,
  }).format;
}

function WorkshopDuesCard() {
  const t = useTranslations("dashboard");
  const money = useRupees();
  const [jobs, setJobs] = useState<ServiceJob[] | null>();
  const [dues, setDues] = useState<DuesSummary | null>();
  const [stock, setStock] = useState<StockSummary | null>();

  useEffect(() => {
    apiJson.get<ServiceJob[]>("/v1/service/jobs").then(setJobs).catch(() => setJobs(null));
    apiJson.get<DuesSummary>("/v1/dues/summary").then(setDues).catch(() => setDues(null));
    apiJson.get<StockSummary>("/v1/stock/summary").then(setStock).catch(() => setStock(null));
  }, []);

  const totals = [
    { label: t("usedSales"), href: "/stock", source: stock, value: stock?.sold_value_this_month },
    { label: t("collections"), href: "/dues", source: dues, value: dues?.collected_this_month },
    { label: t("duesOutstanding"), href: "/dues", source: dues, value: dues?.outstanding },
  ];
  return (
    <section className="min-w-0 space-y-3 rounded-3xl border-border-button-default bg-background-primary-default" data-testid="workshop-dues">
      <div className="grid divide-y divide-separator-border rounded-3xl bg-accent-500/10 sm:grid-cols-3 sm:divide-x sm:divide-y-0">
        {totals.map(({ label, href, value, source }) => (
          <Link key={label} href={href} className="flex min-h-16 min-w-0 items-center justify-between gap-2 px-4 py-2 sm:flex-col sm:items-start sm:py-4 outline-none hover:bg-accent-500/10 focus-visible:ring-2 focus-visible:ring-border-focus-ring">
            <span className="text-body-medium text-text-secondary">{label}</span>
            <span className="max-w-full shrink-0 text-title-3-semibold sm:text-title-1-medium tabular-nums text-text-primary">
              {source === undefined ? "…" : value != null && value !== "" ? money(Number(value)) : t("unavailable")}
            </span>
          </Link>
        ))}
      </div>
      <div className="grid grid-cols-2 gap-2 px-2 pb-2 text-body-2-regular sm:grid-cols-3">
        <Link href="/stock" className="flex min-h-12 items-center gap-2 rounded-xl px-2 hover:bg-background-secondary-hover">
          <Tractor className="size-5 shrink-0" aria-hidden />
          <span>{t("usedStock")} · {stock ? stock.available + stock.reserved : stock === null ? t("unavailable") : "…"}
            {stock && <span className="block text-text-secondary">{t("stockAged", { value: money(Number(stock.stock_value)), n: stock.aged_90 })}</span>}
          </span>
        </Link>
        <Link href="/service" className="flex min-h-12 items-center gap-2 rounded-xl px-2 hover:bg-background-secondary-hover">
          <Wrench className="size-5 shrink-0" aria-hidden />
          <span>{t("workshop")} · {jobs?.length ?? (jobs === null ? t("unavailable") : "…")}
            {jobs && <span className="block text-text-secondary">{t("jobsReady", { n: jobs.filter(job => job.status === "ready").length })}</span>}
          </span>
        </Link>
        {dues && <Link href="/dues" className="col-span-2 sm:col-span-1 flex min-h-12 items-center gap-2 rounded-xl px-2 hover:bg-background-secondary-hover">
          <IndianRupee className="size-5 shrink-0" aria-hidden />
          {t("duesOverdue", { amount: money(Number(dues.overdue)) })}
        </Link>}
      </div>
    </section>
  );
}

function BriefCard() {
  const t = useTranslations("dashboard");
  const [settings, setSettings] = useState<BriefSettings | null>(null);
  const [preview, setPreview] = useState<BriefPreview | null>(null);
  const [showPreview, setShowPreview] = useState(false);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    apiJson.get<BriefSettings>("/v1/dealer/brief-settings").then(setSettings).catch(() => {});
  }, []);

  const save = async (next: Pick<BriefSettings, "enabled" | "time">) => {
    setSaving(true);
    try {
      setSettings(await apiJson.put<BriefSettings>("/v1/dealer/brief-settings", next));
    } finally {
      setSaving(false);
    }
  };

  const togglePreview = async () => {
    if (!showPreview && !preview) {
      setPreview(await apiJson.get<BriefPreview>("/v1/dealer/brief/preview"));
    }
    setShowPreview((v) => !v);
  };

  if (!settings) return null;
  const times: string[] = [];
  for (let h = 5; h <= 11; h++)
    for (const m of ["00", "15", "30", "45"]) {
      if (h === 11 && m !== "00") break;
      times.push(`${String(h).padStart(2, "0")}:${m}`);
    }

  return (
    <Card className="min-w-0 space-y-3 rounded-3xl border-border-button-default bg-background-primary-default" data-testid="brief-card">
      <div className="flex items-center justify-between gap-3">
        <div>
          <h2 className="flex items-center gap-2 text-title-3-semibold">
            <MessageCircle className="h-4 w-4" /> {t("briefTitle")}
          </h2>
          <p className="text-sm text-muted">{t("briefBody")}</p>
        </div>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            className="h-5 w-5 accent-primary"
            checked={settings.enabled}
            disabled={saving}
            onChange={(e) => save({ enabled: e.target.checked, time: settings.time })}
            data-testid="brief-enabled"
          />
          {settings.enabled ? t("on") : t("off")}
        </label>
      </div>
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <span className="text-muted">{t("sendAt")}</span>
        <select
          className="h-9 rounded-lg border border-border bg-surface px-2"
          value={settings.time}
          disabled={saving || !settings.enabled}
          onChange={(e) => save({ enabled: settings.enabled, time: e.target.value })}
          data-testid="brief-time"
        >
          {times.map((x) => (
            <option key={x} value={x}>
              {x}
            </option>
          ))}
        </select>
        <span className="text-muted">IST</span>
        <Button variant="ghost" size="sm" onClick={togglePreview} className="ml-auto">
          {showPreview ? t("hidePreview") : t("preview")}
        </Button>
      </div>
      {showPreview && preview && (
        <pre
          className="whitespace-pre-wrap rounded-xl bg-primary/15 p-3 font-sans text-sm text-foreground"
          data-testid="brief-preview"
        >
          {preview.text}
        </pre>
      )}
    </Card>
  );
}

function AttentionRow({ a, overdue }: { a: NonNullable<Dashboard["attention"]>; overdue: number }) {
  const dashboard = useTranslations("dashboard");
  const t = useTranslations("dashboard.attention");
  const money = useRupees();
  const items = [
    { n: overdue, href: "#overdue", Icon: Clock, label: dashboard("overdueTitle") + " · " + overdue, hot: true },
    { n: a.handoffs, href: "/inbox", Icon: MessagesSquare, label: t("handoffs", { n: a.handoffs }), hot: true },
    { n: a.jobs_ready, href: "/service", Icon: Wrench, label: t("jobsReady", { n: a.jobs_ready }) },
    { n: a.dues_overdue, href: "/dues", Icon: IndianRupee, hot: true,
      label: t("duesOverdue", { n: a.dues_overdue, amount: money(Number(a.dues_overdue_amount)) }) },
    { n: a.aged_stock, href: "/stock", Icon: Tractor, label: t("agedStock", { n: a.aged_stock }) },
    { n: a.stock_opens_24h, href: "/stock", Icon: Eye, label: t("stockOpens", { n: a.stock_opens_24h }) },
  ].filter((x) => x.n > 0);
  return (
    <section className="rounded-3xl border border-border-button-default bg-background-primary-default p-4" data-testid="attention">
      <h2 className="mb-2 text-title-3-semibold">{t("title")}</h2>
      {items.length === 0 ? (
        <p className="flex items-center gap-2 text-sm text-muted"><CheckCircle2 className="h-4 w-4 text-primary" /> {t("clear")}</p>
      ) : (
        <div className="flex flex-col gap-1 sm:flex-row sm:flex-wrap sm:gap-2">
          {items.map(({ href, Icon, label, hot }) => (
            <Link key={label} href={href}
              className={cx("flex min-h-12 items-center gap-2 rounded-xl px-2 text-body-medium outline-none hover:bg-background-secondary-hover focus-visible:ring-2 focus-visible:ring-border-focus-ring sm:rounded-full sm:bg-background-secondary-default sm:px-3",
                hot ? "text-text-error-primary" : "text-text-primary")}>
              <Icon className="size-5 shrink-0" aria-hidden /> {label}
              <RiArrowRightSLine className="ms-auto size-5 shrink-0 rtl:rotate-180" aria-hidden />
            </Link>
          ))}
        </div>
      )}
    </section>
  );
}

export default function DashboardPage() {
  const t = useTranslations("dashboard");
  const today = useTranslations("today");
  const source = useTranslations("source");
  const relative = useRelativeTime();
  const [data, setData] = useState<Dashboard | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setData(await apiJson.get<Dashboard>("/v1/dealer/dashboard"));
    } catch (e) {
      setError(e instanceof ApiError && e.status === 403 ? t("ownerOnly") : t("loadFailed"));
    } finally {
      setLoading(false);
    }
  }, [t]);

  useEffect(() => {
    load();
  }, [load]);

  if (loading && !data) return <LoadingSkeleton />;
  if (error) return <ErrorState message={error} onRetry={load} />;
  if (!data) return null;
  const { totals, guide } = data;
  const usageWarnings = Object.entries(data.usage ?? {}).filter(
    ([, metric]) => metric.soft_limit_reached || metric.hard_limit_reached,
  );

  return (
    <div className="space-y-4 pb-4">
      <header className="flex flex-wrap items-center justify-between gap-3 rounded-3xl border border-border-button-default bg-background-primary-default p-4">
        <div>
          <h1 className="text-title-1-medium">{data.dealer_name}</h1>
          <p className="text-sm text-muted">
            {t("updated", { time: fmtTime(data.generated_at) })}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <ButtonLink href="/leads/new" leadingIcon={RiAddLine} className="min-h-12 rounded-full">{today("addLead")}</ButtonLink>
          <Button variant="ghost" size="sm" className="size-12 p-0" disabled={loading} onClick={load} aria-label={t("refresh")}>
            <RefreshCw className={cx("h-4 w-4", loading && "animate-spin")} />
          </Button>
        </div>
      </header>

      {usageWarnings.length > 0 && (
        <Card className="p-3" data-testid="usage-warnings">
          <ul className="space-y-2 text-sm">
            {usageWarnings.map(([metric, status]) => (
              <li className="flex items-start gap-2" key={metric}>
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
                {t(status.hard_limit_reached ? "usageHard" : "usageSoft", {
                  metric: t(`usageMetric.${metric}`),
                })}
              </li>
            ))}
          </ul>
        </Card>
      )}

      <WorkshopDuesCard key={data.generated_at} />

      <div className="grid gap-4 lg:grid-cols-2">
        {data.attention && <AttentionRow a={data.attention} overdue={totals.overdue} />}
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:order-first lg:col-span-2">
          <Tile
            testId="tile-open"
            label={t("open")}
            value={totals.open_leads}
            sub={t("hot", { n: totals.hot_open })}
          />
          <Tile testId="tile-new" label={t("newToday")} value={totals.new_today} />
          <Tile
            testId="tile-overdue"
            label={t("overdue")}
            value={totals.overdue}
            tone="danger"
            sub={totals.overdue ? t("overdueSub") : t("allClear")}
          />
          <Tile
            testId="tile-won"
            label={t("wonMonth")}
            value={totals.won_mtd}
            sub={t("lostMonth", { n: totals.lost_mtd })}
          />
        </div>

        <Card className="space-y-3 rounded-3xl border-border-button-default bg-background-primary-default">
          <h2 className="text-title-3-semibold">{t("pipelineTitle")}</h2>
          <Pipeline rows={data.pipeline} />
          {data.sources_mtd.length > 0 && (
            <p className="text-body-2-regular text-text-secondary">
              {t("sourcesMonth")}{" "}
              {data.sources_mtd.map((s) => `${source(s.source)} ${s.count}`).join(" · ")}
            </p>
          )}
        </Card>

        <AiTeam data={data} />

        <Card className="min-w-0 space-y-3 rounded-3xl border-border-button-default bg-background-primary-default" data-testid="guide-card">
          <div className="flex items-center justify-between">
            <h2 className="text-title-3-semibold">{t("guideTitle")}</h2>
            {guide.response_rate_30d !== null && (
              <span className="text-sm text-muted">
                {t("responseRate", { pct: Math.round(guide.response_rate_30d * 100) })}
              </span>
            )}
          </div>
          <p className="text-sm text-muted">
            {t("guideSummary", {
              pending: guide.pending,
              received: guide.received_30d,
              lost: guide.rerouted_away_30d,
            })}
          </p>
          {guide.due_soon > 0 && (
            <Badge tone="danger" className="gap-1">
              <Clock className="h-3 w-3" /> {t("dueSoon", { n: guide.due_soon })}
            </Badge>
          )}
          <ul className="divide-y divide-border">
            {data.guide_leads.map((g) => (
              <li key={g.lead_id}>
                <Link
                  href={`/leads/${g.lead_id}`}
                  className="flex items-center justify-between gap-2 py-2 text-sm hover:bg-subtle"
                >
                  <span>
                    {g.customer_name}
                    {g.model_interest && (
                      <span className="text-muted"> · {g.model_interest}</span>
                    )}
                  </span>
                  <span className="shrink-0 text-body-2-regular text-text-secondary">
                    {t("respondBy", { time: fmtDateTime(g.sla_due_at) })}
                  </span>
                </Link>
              </li>
            ))}
            {data.guide_leads.length === 0 && (
              <li className="py-2 text-sm text-muted">{t("guideEmpty")}</li>
            )}
          </ul>
        </Card>

        <Card className="min-w-0 space-y-3 rounded-3xl border-border-button-default bg-background-primary-default" id="overdue" data-testid="overdue-card">
          <h2 className="text-title-3-semibold">{t("overdueTitle")}</h2>
          <ul className="divide-y divide-border">
            {data.overdue_leads.map((o) => (
              <li key={o.lead_id}>
                <Link
                  href={`/leads/${o.lead_id}`}
                  className="flex items-center justify-between gap-2 py-2 text-sm hover:bg-subtle"
                >
                  <span className="min-w-0">
                    <span className="block truncate">
                      {o.customer_name}
                      {o.model_interest && (
                        <span className="text-muted"> · {o.model_interest}</span>
                      )}
                    </span>
                    <span className="text-body-2-regular text-text-secondary">{o.owner_name ?? "—"}</span>
                  </span>
                  <span className="flex shrink-0 items-center gap-1 text-xs text-danger">
                    <AlertTriangle className="h-3 w-3" aria-hidden />
                    {relative(o.next_action_at)}
                  </span>
                </Link>
              </li>
            ))}
            {data.overdue_leads.length === 0 && (
              <li className="py-2 text-sm text-muted">{t("allClear")}</li>
            )}
          </ul>
        </Card>

        <FunnelCard />

        <SourceCard />

        <Card className="min-w-0 space-y-3 rounded-3xl border-border-button-default bg-background-primary-default" id="team-today" data-testid="staff-card">
          <h2 className="text-title-3-semibold">{t("teamTitle")}</h2>
          <div className="max-w-full overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-body-2-regular text-text-secondary">
                <tr>
                  <th className="py-1 text-left font-normal">{t("colName")}</th>
                  <th className="py-1 text-right font-normal">{t("colOpen")}</th>
                  <th className="py-1 text-right font-normal">{t("colOverdue")}</th>
                  <th className="py-1 text-right font-normal">{t("colToday")}</th>
                </tr>
              </thead>
              <tbody className="tabular-nums">
                {data.staff.map((s) => (
                  <tr key={s.user_id} className="border-t border-border">
                    <td className="py-1.5">
                      {s.name} <span className="text-body-2-regular text-text-secondary">{s.role}</span>
                    </td>
                    <td className="text-right">{s.open_leads}</td>
                    <td className={cx("text-right", s.overdue > 0 && "font-medium text-danger")}>
                      {s.overdue}
                    </td>
                    <td className="text-right">
                      {s.done_today}/{s.done_today + s.due_today}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      </div>

      <BriefCard />
    </div>
  );
}
