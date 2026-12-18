// Mirrors the Pydantic schemas in apps/api/app/schemas/.
// When openapi-typescript lands, regenerate this file instead.

export type Role = "owner" | "sales" | "recovery" | "service" | "platform_admin";
export type Stage =
  | "new"
  | "contacted"
  | "qualified"
  | "visit_planned"
  | "negotiation"
  | "won"
  | "lost";
// agrodesk_guide = routed from a farmer's consented buying interest; never set by hand.
export type Source = "facebook" | "walk_in" | "referral" | "oem" | "other" | "agrodesk_guide";
export type Score = "hot" | "warm" | "dead";
export type TaskStatus = "pending" | "done" | "skipped";
export type Outcome =
  | "not_picked"
  | "interested"
  | "visit_planned"
  | "price_issue"
  | "bought_elsewhere"
  | "not_interested"
  | "other"
  // service_reminder tasks
  | "booked"
  | "not_needed"
  | "sold_tractor"
  // dues_followup tasks
  | "promised_to_pay"
  | "paid"
  | "refused"
  | "dispute";

export interface Profile {
  id: string;
  kind: "staff" | "farmer";
  role: string;
  dealer_id: string | null;
  display_name: string;
}

export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: string;
  active_kind: "staff" | "farmer" | "account";
  active_profile_id: string | null;
  profiles: Profile[];
}

/** A location row. id is the official LGD code. */
export interface Place {
  id: number;
  name: string;
  name_en: string;
}

export interface NearbyTehsil extends Place {
  rank: number; // 0 self, 1.. curated neighbour, 99 same-district fallback
}

export interface FarmerMe {
  id: string;
  display_name: string;
  language: string;
  phone: string;
  status: string;
  state: Place;
  district: Place;
  tehsil: Place;
  village: Place | null;
}

export interface Me {
  id: string;
  dealer_id: string | null;
  name: string;
  phone: string;
  role: Role;
  active: boolean;
}

export interface ActivityItem {
  kind: "lead" | "job" | "due" | "stock";
  title: string;
  subtitle: string | null;
  status: string | null;
  amount: string | null;
  entity_id: string;
  at: string;
}

export interface Customer {
  id: string;
  dealer_id: string;
  name: string;
  phone: string;
  language: string;
  village: string | null;
  farm_size_acres: string | null;
  crop: string | null;
  notes: string | null;
  consent_whatsapp: boolean;
  consent_call: boolean;
  opted_out_at: string | null;
}

export interface Lead {
  id: string;
  dealer_id: string;
  customer_id: string;
  source: Source;
  referrer_customer_id: string | null;
  model_interest: string | null;
  stage: Stage;
  score: Score | null;
  owner_user_id: string | null;
  next_action_at: string | null;
  lost_reason: string | null;
  won_at: string | null;
  campaign: string | null;
  ad_name: string | null;
  created_via: string;
  created_at: string;
  needs_human?: boolean;
  hp_wanted?: number | null;
  budget_max?: string | null;
}

export interface LeadEvent {
  id: string;
  lead_id: string;
  type: string;
  payload: Record<string, unknown>;
  actor_type: string;
  actor_id: string | null;
  occurred_at: string;
}

export interface Task {
  id: string;
  dealer_id: string;
  lead_id: string | null;
  service_job_id?: string | null;
  due_id?: string | null;
  user_id: string;
  due_at: string;
  type: "follow_up" | "service_reminder" | "dues_followup" | string;
  status: TaskStatus;
  outcome: string | null;
  completed_at: string | null;
}

export interface QuickAddBody {
  name: string;
  phone: string;
  language?: string;
  source: Source;
  model_interest?: string | null;
  next_action_at: string;
  owner_user_id?: string | null;
  campaign?: string | null;
  ad_name?: string | null;
  score?: Score | null;
  hp_wanted?: number | null;
  budget_max?: string | null;
}

export type InterestStatus = "routing" | "assigned" | "waitlist" | "cancelled" | "closed";
export type Timeline = "now" | "1_3_months" | "3_6_months" | "later";

export interface Interest {
  id: string;
  status: InterestStatus;
  brand_hint: string | null;
  hp_min: number | null;
  hp_max: number | null;
  timeline: Timeline;
  notes: string | null;
  reroute_count: number;
  dealer_name: string | null;
  dealer_phone: string | null;
  created_at: string;
}

export interface ConsentText {
  version: string;
  language: string;
  text: string;
}

// ---- owner dashboard (apps/api/app/schemas/dashboard.py) ----
export interface Dashboard {
  usage?: Record<string, {
    quantity: number;
    limit_soft: number | null;
    limit_hard: number | null;
    soft_limit_reached: boolean;
    hard_limit_reached: boolean;
  }>;
  dealer_name: string;
  day: string;
  generated_at: string;
  totals: {
    open_leads: number;
    hot_open: number;
    new_today: number;
    won_today: number;
    won_mtd: number;
    lost_mtd: number;
    overdue: number;
  };
  pipeline: { stage: Stage; count: number }[];
  sources_mtd: { source: Source; count: number }[];
  overdue_leads: {
    lead_id: string;
    customer_name: string;
    model_interest: string | null;
    owner_name: string | null;
    score: Score | null;
    next_action_at: string;
  }[];
  guide: {
    pending: number;
    due_soon: number;
    received_30d: number;
    responded_30d: number;
    rerouted_away_30d: number;
    response_rate_30d: number | null;
  };
  guide_leads: {
    lead_id: string;
    customer_name: string;
    model_interest: string | null;
    sla_due_at: string;
  }[];
  staff: {
    user_id: string;
    name: string;
    role: Role;
    open_leads: number;
    overdue: number;
    due_today: number;
    done_today: number;
  }[];
  attention?: {
    handoffs: number;
    aged_stock: number;
    stock_opens_24h: number;
    jobs_ready: number;
    dues_overdue: number;
    dues_overdue_amount: string;
  } | null;
}

export interface ConversionFunnel {
  period_days: number | null;
  total: number;
  stages: { stage: string; count: number }[];
  won: number;
  lost: number;
  win_rate: number | null;
  avg_days_to_close: number | null;
}

export interface SourceBreakdown {
  period_days: number | null;
  sources: { source: string; count: number }[];
  total: number;
  top_source: string | null;
}

export interface BriefSettings {
  enabled: boolean;
  time: string;
  language: string;
}

export interface BriefPreview {
  template_name: string;
  language: string;
  template_vars: Record<string, string>;
  text: string;
}

// ---- service jobs + dues (apps/api/app/schemas/service.py) ----
export type JobType = "free_service" | "paid_service" | "warranty" | "repair" | "breakdown";
export type JobStatus = "open" | "in_progress" | "ready" | "delivered" | "cancelled";
export type DueKind = "tractor_balance" | "service_bill" | "parts" | "implement" | "other";
export type DueStatus = "open" | "settled" | "written_off";
export type DueBucket = "not_due" | "0_30" | "31_60" | "61_90" | "90_plus" | "closed";
export type PayMode = "cash" | "upi" | "cheque" | "bank" | "other";

export interface ServiceJob {
  id: string;
  job_no: number;
  job_type: JobType;
  status: JobStatus;
  customer_id: string;
  customer_name: string;
  customer_phone: string;
  tractor_model: string;
  registration_no: string | null;
  hour_meter: number | null;
  complaint: string;
  work_done: string | null;
  assigned_user_id: string | null;
  assigned_name: string | null;
  promised_at: string | null;
  estimate_amount: string | null;
  final_amount: string | null;
  amount_paid: string | null;
  ready_at: string | null;
  delivered_at: string | null;
  cancelled_reason: string | null;
  next_service_due_on: string | null;
  next_service_due_hours?: number | null;
  discount_amount?: string;
  lines?: JobLine[];
  totals?: JobTotals | null;
  due_id: string | null;
  created_at: string;
}

export interface Due {
  id: string;
  customer_id: string;
  customer_name: string;
  customer_phone: string;
  service_job_id: string | null;
  kind: DueKind;
  description: string | null;
  amount: string;
  balance: string;
  due_on: string;
  days_overdue: number;
  bucket: DueBucket;
  status: DueStatus;
  assigned_user_id: string | null;
  assigned_name: string | null;
  promised_on: string | null;
  disputed: boolean;
  last_contact_at: string | null;
  closed_at: string | null;
  write_off_reason: string | null;
  created_at: string;
}

export interface DuePaymentRow {
  id: string;
  amount: string;
  mode: PayMode;
  reference: string | null;
  received_on: string;
  recorded_by_name: string | null;
  created_at: string;
}

export interface DueDetail extends Due {
  payments: DuePaymentRow[];
}

export interface DuesSummary {
  open_count: number;
  outstanding: string;
  overdue: string;
  promised_this_week: string;
  collected_this_month: string;
  buckets: { bucket: Exclude<DueBucket, "closed">; count: number; balance: string }[];
}

// ---- dealer settings (apps/api/app/schemas/user.py, dashboard.py, routing.py) ----
export type StaffRole = "owner" | "sales" | "recovery" | "service";

export interface StaffMember {
  id: string;
  dealer_id: string | null;
  name: string;
  phone: string;
  role: StaffRole;
  active: boolean;
  open_leads: number;
  pending_tasks: number;
  open_dues: number;
  active_jobs: number;
}

export type Weekday = "mon" | "tue" | "wed" | "thu" | "fri" | "sat" | "sun";

export interface DealerProfile {
  id: string;
  name: string;
  brands: string[];
  city: string | null;
  district: string | null;
  state: string | null;
  default_language: string;
  whatsapp_number: string | null;
  business_hours: Record<Weekday, [string, string] | null>;
  verified: boolean;
  status: string;
}

export interface ServiceArea {
  tehsil_id: number;
  name: string;
  name_en: string;
  is_home: boolean;
}

// ---- used stock (apps/api/app/schemas/stock.py) ----
export type StockKind = "tractor" | "implement";
export type StockCondition = "excellent" | "good" | "fair" | "needs_work";
export type StockStatus = "available" | "reserved" | "sold" | "withdrawn";

export interface StockPhoto {
  id: string;
  url: string;
  width: number;
  height: number;
}

export interface StockItem {
  id: string;
  kind: StockKind;
  brand: string;
  model: string;
  year: number | null;
  hours: number | null;
  hp: number | null;
  registration_no: string | null;
  condition: StockCondition;
  description: string | null;
  remarks: string | null;
  asking_price: string;
  purchase_price: string | null;
  acquired_on: string;
  days_in_stock: number;
  status: StockStatus;
  reserved_customer_name: string | null;
  reserved_customer_phone: string | null;
  reserved_until: string | null;
  sold_customer_name: string | null;
  sold_price: string | null;
  sold_at: string | null;
  withdrawn_reason: string | null;
  due_id: string | null;
  photos: StockPhoto[];
  created_at: string;
  match_count?: number | null;
}

/** Count of open stock items per ageing band. */
export interface AgeingBuckets {
  fresh: number;  // 0-30 days
  mid: number;    // 31-60 days
  old: number;    // 61-90 days
  critical: number; // 90+ days
}

export interface StockSummary {
  available: number;
  reserved: number;
  stock_value: string;
  aged_90: number;
  ageing: AgeingBuckets;
  sold_this_month: number;
  sold_value_this_month: string;
}

// ---- Riva handoff inbox ----
export type InboxAuthor = "customer" | "riva" | "staff" | "system";
export type InboxMediaKind = "audio" | "image" | "video" | "document" | "sticker" | "unknown";

export interface AgentRunBrief {
  outcome: string;
  reason: string | null;
  at: string;
}

export interface AgentRunDetail extends AgentRunBrief {
  intent: string | null;
  model: string | null;
  prompt_version: string | null;
  trace: string[];
  tokens_in: number;
  tokens_out: number;
  cost_usd: number;
  latency_ms: number;
}

export interface InboxThreadSummary {
  customer_id: string;
  customer_name: string;
  phone: string;
  opted_out: boolean;
  lead_id: string | null;
  lead_stage: string | null;
  needs_human: boolean;
  owner_user_id: string | null;
  owner_user_name: string | null;
  last_message: { author: InboxAuthor; text: string; media_kind: InboxMediaKind | null; at: string } | null;
  last_run: AgentRunBrief | null;
  handoff_reason: string | null;
  window_open: boolean;
  window_closes_at: string | null;
}

export interface InboxItem {
  id: string;
  kind: "message" | "outbox";
  author: InboxAuthor;
  staff_name: string | null;
  text: string;
  media_url: string | null;
  transcript: string | null;
  media_kind: InboxMediaKind | null;
  status: string;
  error: string | null;
  at: string;
  run: AgentRunDetail | null;
}

export interface InboxThread {
  customer_id: string;
  customer_name: string;
  phone: string;
  language: string;
  opted_out: boolean;
  consent_whatsapp: boolean;
  lead_id: string | null;
  lead_stage: string | null;
  needs_human: boolean;
  agent_enabled: boolean;
  owner_user_id: string | null; // assigned staff member
  owner_user_name: string | null;
  window_open: boolean;
  window_closes_at: string | null;
  items: InboxItem[];
}

// ---- used stock <-> leads ----
export type MatchReason = "hp" | "hp_near" | "budget" | "budget_near" | "brand" | "model";

export interface StockLink {
  status: "shared" | "interested" | "not_interested";
  shared_at: string | null;
  share_count: number;
  view_count: number;
  last_viewed_at: string | null;
  revoked_at: string | null;
}

export interface StockLeadMatch {
  lead_id: string;
  customer_id: string;
  customer_name: string;
  phone: string;
  stage: Stage;
  score: Score | null;
  model_interest: string | null;
  hp_wanted: number | null;
  budget_max: string | null;
  match_score: number;
  reasons: MatchReason[];
  link: StockLink | null;
  opted_out: boolean;
  window_open: boolean;
}

export interface LeadStockMatch {
  stock_id: string;
  kind: StockKind;
  brand: string;
  model: string;
  year: number | null;
  hours: number | null;
  hp: number | null;
  asking_price: string;
  status: string;
  cover_url: string | null;
  match_score: number;
  reasons: MatchReason[];
  link: StockLink | null;
}

export interface PublicListing {
  kind: StockKind;
  brand: string;
  model: string;
  year: number | null;
  hours: number | null;
  hp: number | null;
  condition: StockCondition;
  description: string | null;
  asking_price: string | null;
  status: "available" | "reserved" | "gone";
  photos: string[];
  dealer_name: string;
  dealer_city: string | null;
  dealer_phone: string | null;
}

// ---- public browse ----

export interface BrowseItem {
  id: string;
  kind: StockKind;
  brand: string;
  model: string;
  year: number | null;
  hours: number | null;
  hp: number | null;
  condition: StockCondition;
  description: string | null;
  asking_price: string;
  cover_url: string | null;
  dealer_name: string;
  dealer_city: string | null;
  dealer_phone: string | null;
}

export interface BrowseResponse {
  items: BrowseItem[];
  total: number;
}

// ---- job card ----
export type JobLineKind = "part" | "labour" | "other";

export interface JobLine {
  id: string;
  kind: JobLineKind;
  description: string;
  part_no: string | null;
  qty: string;
  unit_price: string;
  amount: string;
}

export interface JobTotals {
  parts: string;
  labour: string;
  other: string;
  subtotal: string;
  discount: string;
  total: string;
}

export interface PartSuggest {
  kind: JobLineKind;
  description: string;
  part_no: string | null;
  unit_price: string;
  uses: number;
}

export interface JobCard {
  dealer_name: string;
  dealer_city: string | null;
  dealer_phone: string | null;
  job: ServiceJob;
  printed_at: string;
}

export interface PartItem {
  id: string;
  part_no: string;
  description: string;
  unit_price: string;
  cost_price: string | null;
  qty_on_hand: string;
  min_qty: string;
  low_stock: boolean;
  created_at: string;
  updated_at: string;
}

export interface PartListResponse {
  items: PartItem[];
  total: number;
  low_stock_count: number;
}
