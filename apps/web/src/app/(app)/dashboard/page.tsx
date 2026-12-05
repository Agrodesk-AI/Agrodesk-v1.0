"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  Users,
  Flame,
  ListChecks,
  Trophy,
  Percent,
  AlertTriangle,
  RefreshCw,
  Plus,
  Clock,
  ChevronRight,
  TrendingUp,
  TrendingDown,
  Search,
  Bell,
  Calendar,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import {
  ChartContainer,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from "@/components/ui/chart";
import {
  Bar,
  BarChart,
  XAxis,
  YAxis,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
} from "recharts";
import {
  type DashboardData,
  type DashboardStats,
  fetchDashboard,
} from "@/lib/dashboard";
import { cn } from "@/lib/utils";

/* ── Chart configs ───────────────────────────────────── */

const revenueConfig: ChartConfig = {
  sales: { label: "Sales", color: "var(--chart-1)" },
  rentals: { label: "Rentals", color: "var(--chart-2)" },
};

const pipelineColors: Record<string, string> = {
  new: "#3B82F6",
  contacted: "#0EA5E9",
  qualified: "#97BC62",
  visit_planned: "#F2A900",
  negotiation: "#F97316",
  won: "#1F4D2B",
  lost: "#6B7280",
};

/* ── KPI Stat Card ───────────────────────────────────── */

function StatCard({
  label,
  value,
  delta,
  Icon,
  variant = "default",
}: {
  label: string;
  value: string | number;
  delta?: number;
  Icon: typeof Users;
  variant?: "default" | "featured" | "accent" | "danger";
}) {
  const isFeatured = variant === "featured";

  return (
    <Card
      className={cn(
        "relative overflow-hidden transition-shadow duration-200 hover:shadow-card-hover",
        isFeatured &&
          "border-forest-800 bg-gradient-to-br from-forest-900 via-primary to-forest-800 text-white",
      )}
    >
      <CardContent className="p-5">
        <div className="flex items-start justify-between">
          <div className="space-y-2">
            <p
              className={cn(
                "text-label-md",
                isFeatured ? "text-lime-200/80" : "text-muted",
              )}
            >
              {label}
            </p>
            <p className="font-tabular text-headline-lg">{value}</p>
            {delta !== undefined && (
              <div
                className={cn(
                  "flex items-center gap-1 text-label-sm font-medium",
                  delta >= 0
                    ? isFeatured
                      ? "text-lime-300"
                      : "text-green-600"
                    : "text-danger",
                )}
              >
                {delta >= 0 ? (
                  <TrendingUp className="h-3.5 w-3.5" />
                ) : (
                  <TrendingDown className="h-3.5 w-3.5" />
                )}
                {delta >= 0 ? "+" : ""}
                {delta}% vs last month
              </div>
            )}
          </div>
          <div
            className={cn(
              "flex h-10 w-10 items-center justify-center rounded-xl",
              isFeatured ? "bg-lime-400/20" : "bg-primary/10",
            )}
          >
            <Icon
              className={cn(
                "h-5 w-5",
                isFeatured ? "text-lime-300" : "text-primary",
              )}
            />
          </div>
        </div>
      </CardContent>
    </Card>
  );
}

/* ── Pipeline Stage Bar ──────────────────────────────── */

function PipelineBar({
  stage,
  count,
  pct,
  color,
}: {
  stage: string;
  count: number;
  pct: number;
  color: string;
}) {
  const labels: Record<string, string> = {
    new: "New",
    contacted: "Contacted",
    qualified: "Qualified",
    visit_planned: "Visit Planned",
    negotiation: "Negotiation",
    won: "Won",
    lost: "Lost",
  };

  return (
    <div className="space-y-1.5">
      <div className="flex items-center justify-between text-label-md">
        <span className="text-on-surface">{labels[stage] ?? stage}</span>
        <span className="font-tabular text-muted">{count}</span>
      </div>
      <div className="h-2 overflow-hidden rounded-full bg-surface-variant">
        <div
          className="h-full rounded-full transition-all duration-500 ease-spring"
          style={{ width: `${pct}%`, backgroundColor: color }}
        />
      </div>
    </div>
  );
}

/* ── Follow-up Row ───────────────────────────────────── */

function FollowUpRow({
  name,
  model,
  stage,
  due,
  priority,
}: {
  name: string;
  model: string;
  stage: string;
  due: string;
  priority: "high" | "medium" | "low";
}) {
  const priorityStyles = {
    high: "bg-danger/10 text-danger border-danger/20",
    medium: "bg-amber-50 text-amber-700 border-amber-200",
    low: "bg-primary-50 text-primary border-primary-200",
  };

  return (
    <div className="group flex items-center gap-3 rounded-xl p-3 transition-colors hover:bg-surface-variant">
      <div className="flex-1 min-w-0">
        <p className="truncate text-body-md font-medium text-on-surface">
          {name}
        </p>
        <p className="truncate text-label-md text-muted">{model}</p>
      </div>
      <span
        className={cn("shrink-0 rounded-full border px-2 py-0.5 text-label-sm", priorityStyles[priority])}
      >
        {due}
      </span>
      <ChevronRight className="h-4 w-4 shrink-0 text-muted opacity-0 transition-opacity group-hover:opacity-100" />
    </div>
  );
}

/* ── Greeting ────────────────────────────────────────── */

function getGreeting(): string {
  const hour = new Date().getHours();
  if (hour < 12) return "Good morning";
  if (hour < 17) return "Good afternoon";
  return "Good evening";
}

function getSeason(): { label: string; emoji: string } {
  const month = new Date().getMonth();
  if (month >= 2 && month <= 5) return { label: "Kharif prep", emoji: "🌱" };
  if (month >= 6 && month <= 9) return { label: "Kharif season", emoji: "🌾" };
  if (month >= 10 || month <= 1) return { label: "Rabi season", emoji: "🌿" };
  return { label: "", emoji: "" };
}

/* ── Loading skeleton ────────────────────────────────── */

function DashboardSkeleton() {
  return (
    <div className="space-y-6 animate-fade-in-up">
      <div className="space-y-2">
        <Skeleton className="h-8 w-64" />
        <Skeleton className="h-5 w-40" />
      </div>
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {Array.from({ length: 4 }).map((_, i) => (
          <Skeleton key={i} className="h-32 rounded-xl" />
        ))}
      </div>
      <div className="grid gap-6 lg:grid-cols-2">
        <Skeleton className="h-80 rounded-xl" />
        <Skeleton className="h-80 rounded-xl" />
      </div>
    </div>
  );
}

/* ── Main Dashboard ──────────────────────────────────── */

export default function DashboardPage() {
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    const d = await fetchDashboard();
    setData(d);
    setLoading(false);
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  if (loading || !data) return <DashboardSkeleton />;

  const { stats, pipeline, revenue, followUps, activity } = data;
  const season = getSeason();

  const formatCurrency = (val: number) => {
    if (val >= 100000) return `₹${(val / 100000).toFixed(1)}L`;
    if (val >= 1000) return `₹${(val / 1000).toFixed(0)}K`;
    return `₹${val}`;
  };

  return (
    <div className="space-y-6 animate-fade-in-up">
      {/* Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-headline-lg text-on-surface">
            {getGreeting()}, Vikram
          </h1>
          <div className="mt-1 flex items-center gap-2 text-body-md text-muted">
            <span>Here&apos;s your dealership overview</span>
            {season.label && (
              <span
                className="rounded-full border border-lime-300 bg-lime-50 px-2.5 py-0.5 text-primary text-label-sm"
              >
                {season.emoji} {season.label}
              </span>
            )}
          </div>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={load}
            className="gap-1.5"
          >
            <RefreshCw className="h-4 w-4" />
            Refresh
          </Button>
          <Button size="sm" asChild className="gap-1.5 bg-primary hover:bg-primary-600">
            <Link href="/leads/new">
              <Plus className="h-4 w-4" />
              Add lead
            </Link>
          </Button>
        </div>
      </div>

      {/* KPI Row — 4 columns on desktop */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard
          label="Total Leads"
          value={stats.total_leads}
          delta={stats.leads_delta}
          Icon={Users}
          variant="featured"
        />
        <StatCard
          label="Hot Leads"
          value={stats.hot_leads}
          Icon={Flame}
          variant="accent"
        />
        <StatCard
          label="Won This Month"
          value={stats.won_this_month}
          delta={stats.won_delta}
          Icon={Trophy}
        />
        <StatCard
          label="Conversion Rate"
          value={`${stats.conversion_rate}%`}
          delta={stats.conversion_delta}
          Icon={Percent}
        />
      </div>

      {/* Charts row */}
      <div className="grid gap-6 lg:grid-cols-3">
        {/* Revenue chart — 2 col span */}
        <Card className="lg:col-span-2">
          <CardHeader className="flex-row items-center justify-between pb-2">
            <CardTitle className="text-title-md">
              Sales & Rental Revenue
            </CardTitle>
            <span className="rounded-full border px-2.5 py-0.5 text-label-sm text-muted">
              Last 6 months
            </span>
          </CardHeader>
          <CardContent>
            <ChartContainer config={revenueConfig} className="h-[280px] w-full">
              <BarChart
                data={revenue}
                margin={{ top: 8, right: 8, bottom: 0, left: 0 }}
              >
                <CartesianGrid
                  strokeDasharray="3 3"
                  vertical={false}
                  stroke="#E5E7EB"
                />
                <XAxis
                  dataKey="month"
                  tickLine={false}
                  axisLine={false}
                  className="text-label-sm"
                  tick={{ fill: "#6B7280", fontSize: 12 }}
                />
                <YAxis
                  tickLine={false}
                  axisLine={false}
                  tickFormatter={(v) => formatCurrency(v)}
                  tick={{ fill: "#6B7280", fontSize: 12 }}
                  width={60}
                />
                <ChartTooltip
                  content={
                    <ChartTooltipContent
                      formatter={(value) => formatCurrency(Number(value))}
                    />
                  }
                />
                <Bar
                  dataKey="sales"
                  fill="var(--color-sales)"
                  radius={[6, 6, 0, 0]}
                  barSize={24}
                />
                <Bar
                  dataKey="rentals"
                  fill="var(--color-rentals)"
                  radius={[6, 6, 0, 0]}
                  barSize={24}
                />
              </BarChart>
            </ChartContainer>
          </CardContent>
        </Card>

        {/* Pipeline breakdown */}
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-title-md">Pipeline by Stage</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {pipeline.map((p) => (
              <PipelineBar
                key={p.stage}
                stage={p.stage}
                count={p.count}
                pct={p.pct}
                color={pipelineColors[p.stage] ?? "#6B7280"}
              />
            ))}
          </CardContent>
        </Card>
      </div>

      {/* Bottom row */}
      <div className="grid gap-6 lg:grid-cols-2">
        {/* Priority follow-ups */}
        <Card>
          <CardHeader className="flex-row items-center justify-between pb-2">
            <CardTitle className="text-title-md flex items-center gap-2">
              <Clock className="h-4 w-4 text-muted" />
              Priority Follow-ups
            </CardTitle>
            {stats.tasks_overdue > 0 && (
              <span className="inline-flex items-center rounded-full border border-danger/20 bg-danger/10 px-2.5 py-0.5 text-danger text-label-sm">
                <AlertTriangle className="mr-1 h-3 w-3" />
                {stats.tasks_overdue} overdue
              </span>
            )}
          </CardHeader>
          <CardContent className="space-y-1">
            {followUps.map((f) => (
              <FollowUpRow key={f.id} {...f} />
            ))}
            <Button
              variant="ghost"
              size="sm"
              asChild
              className="mt-2 w-full text-primary"
            >
              <Link href="/today">View all tasks →</Link>
            </Button>
          </CardContent>
        </Card>

        {/* Recent Activity */}
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-title-md">Recent Activity</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="space-y-1">
              {activity.map((a) => {
                const typeConfig: Record<
                  string,
                  { color: string; icon: string }
                > = {
                  stage_changed: { color: "bg-blue-500", icon: "→" },
                  won: { color: "bg-primary", icon: "✓" },
                  created: { color: "bg-secondary", icon: "+" },
                  task_completed: { color: "bg-accent", icon: "✓" },
                };
                const cfg = typeConfig[a.type] ?? {
                  color: "bg-muted",
                  icon: "•",
                };
                const ago = getRelativeTime(a.occurred_at);

                return (
                  <div
                    key={a.id}
                    className="group flex items-start gap-3 rounded-xl p-3 transition-colors hover:bg-surface-variant"
                  >
                    <div
                      className={cn(
                        "mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-xs font-bold text-white",
                        cfg.color,
                      )}
                    >
                      {cfg.icon}
                    </div>
                    <div className="flex-1 min-w-0">
                      <p className="truncate text-body-md text-on-surface">
                        {a.summary}
                      </p>
                      <p className="text-label-sm text-muted">{ago}</p>
                    </div>
                  </div>
                );
              })}
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

function getRelativeTime(iso: string): string {
  const diff = Date.now() - new Date(iso).getTime();
  const mins = Math.floor(diff / 60000);
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  return `${Math.floor(hrs / 24)}d ago`;
}
