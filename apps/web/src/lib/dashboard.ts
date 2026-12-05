// Dashboard data types and fetchers.
// The API endpoints here are designed so the backend can serve them from
// existing tables (leads, tasks, lead_events, customers).

import { apiJson } from "./api";

/* ── KPI stat types ────────────────────────────────────── */

export interface DashboardStats {
  total_leads: number;
  leads_delta: number; // +/- vs previous period
  hot_leads: number;
  tasks_due_today: number;
  tasks_overdue: number;
  won_this_month: number;
  won_delta: number;
  conversion_rate: number; // 0–100
  conversion_delta: number;
}

/* ── Pipeline breakdown ────────────────────────────────── */

export interface PipelineStage {
  stage: string;
  count: number;
  pct: number; // 0–100
}

/* ── Source breakdown ──────────────────────────────────── */

export interface SourceBreakdown {
  source: string;
  count: number;
  pct: number;
}

/* ── Recent activity ──────────────────────────────────── */

export interface ActivityItem {
  id: string;
  type: string;
  summary: string;
  occurred_at: string;
  lead_id?: string;
}

/* ── Trend data ───────────────────────────────────────── */

export interface TrendPoint {
  label: string; // e.g. "Mon", "Tue" or "W1", "W2"
  leads: number;
  won: number;
}

/* ── Revenue data ────────────────────────────────────── */

export interface RevenuePoint {
  month: string;
  sales: number;
  rentals: number;
}

/* ── Follow-up item ──────────────────────────────────── */

export interface FollowUpItem {
  id: string;
  name: string;
  model: string;
  stage: string;
  due: string;
  priority: "high" | "medium" | "low";
}

/* ── Composite response ───────────────────────────────── */

export interface DashboardData {
  stats: DashboardStats;
  pipeline: PipelineStage[];
  sources: SourceBreakdown[];
  activity: ActivityItem[];
  trend: TrendPoint[];
  revenue: RevenuePoint[];
  followUps: FollowUpItem[];
}

/* ── Mock data for UI development ─────────────────────── */

export function mockDashboard(): DashboardData {
  return {
    stats: {
      total_leads: 142,
      leads_delta: 12,
      hot_leads: 23,
      tasks_due_today: 8,
      tasks_overdue: 3,
      won_this_month: 17,
      won_delta: 5,
      conversion_rate: 32,
      conversion_delta: 4,
    },
    pipeline: [
      { stage: "new", count: 38, pct: 27 },
      { stage: "contacted", count: 29, pct: 20 },
      { stage: "qualified", count: 22, pct: 15 },
      { stage: "visit_planned", count: 18, pct: 13 },
      { stage: "negotiation", count: 14, pct: 10 },
      { stage: "won", count: 17, pct: 12 },
      { stage: "lost", count: 4, pct: 3 },
    ],
    sources: [
      { source: "facebook", count: 48, pct: 34 },
      { source: "walk_in", count: 32, pct: 23 },
      { source: "referral", count: 24, pct: 17 },
      { source: "agrodesk_guide", count: 20, pct: 14 },
      { source: "oem", count: 10, pct: 7 },
      { source: "other", count: 8, pct: 5 },
    ],
    activity: [
      { id: "1", type: "stage_changed", summary: "Ramesh → Negotiation (Mahindra 575)", occurred_at: new Date(Date.now() - 25 * 60000).toISOString(), lead_id: "l1" },
      { id: "2", type: "won", summary: "Sunil won — Swaraj 744 FE", occurred_at: new Date(Date.now() - 90 * 60000).toISOString(), lead_id: "l2" },
      { id: "3", type: "created", summary: "New lead from Facebook — Sonalika DI 60", occurred_at: new Date(Date.now() - 150 * 60000).toISOString(), lead_id: "l3" },
      { id: "4", type: "task_completed", summary: "Follow-up done — Priya (John Deere 5310)", occurred_at: new Date(Date.now() - 240 * 60000).toISOString(), lead_id: "l4" },
      { id: "5", type: "stage_changed", summary: "Amit → Visit planned (Mahindra Jivo)", occurred_at: new Date(Date.now() - 320 * 60000).toISOString(), lead_id: "l5" },
    ],
    trend: [
      { label: "Mon", leads: 5, won: 1 },
      { label: "Tue", leads: 8, won: 2 },
      { label: "Wed", leads: 6, won: 3 },
      { label: "Thu", leads: 12, won: 2 },
      { label: "Fri", leads: 9, won: 4 },
      { label: "Sat", leads: 7, won: 3 },
      { label: "Sun", leads: 3, won: 2 },
    ],
    revenue: [
      { month: "Jul", sales: 1850000, rentals: 320000 },
      { month: "Aug", sales: 2100000, rentals: 410000 },
      { month: "Sep", sales: 1920000, rentals: 380000 },
      { month: "Oct", sales: 2450000, rentals: 520000 },
      { month: "Nov", sales: 2800000, rentals: 480000 },
      { month: "Dec", sales: 2200000, rentals: 390000 },
    ],
    followUps: [
      { id: "f1", name: "Ramesh Patil", model: "Mahindra 575 DI", stage: "negotiation", due: "Today", priority: "high" },
      { id: "f2", name: "Sunil Jadhav", model: "Swaraj 744 FE", stage: "visit_planned", due: "Today", priority: "high" },
      { id: "f3", name: "Priya Deshmukh", model: "John Deere 5310", stage: "qualified", due: "Tomorrow", priority: "medium" },
      { id: "f4", name: "Amit Shinde", model: "Mahindra Jivo 245", stage: "contacted", due: "In 2 days", priority: "medium" },
      { id: "f5", name: "Ganesh More", model: "Sonalika DI 60", stage: "new", due: "In 3 days", priority: "low" },
    ],
  };
}

/* ── API fetcher (falls back to mock when endpoint doesn't exist yet) ── */

export async function fetchDashboard(): Promise<DashboardData> {
  try {
    return await apiJson.get<DashboardData>("/v1/dashboard");
  } catch {
    // Backend endpoint not built yet — use mock data for UI development
    return mockDashboard();
  }
}
