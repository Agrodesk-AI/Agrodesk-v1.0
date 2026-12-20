// Mirrors the Pydantic schemas in apps/api/app/schemas/support.py (AGT-09/10).

export type SupportCategory =
  | "complaint"
  | "service_request"
  | "parts_inquiry"
  | "general"
  | "callback";
export type SupportStatus = "open" | "in_progress" | "waiting_customer" | "resolved" | "closed";
export type SupportPriority = "low" | "normal" | "high" | "urgent";

export interface SupportDealer {
  dealer_id: string;
  dealer_name: string;
  customer_id: string;
  language: string;
  city: string | null;
  state: string | null;
}

export interface SupportCaseAck {
  case_id: string;
  case_no: number;
  category: SupportCategory;
  priority: SupportPriority;
  status: SupportStatus;
  acknowledged: boolean;
  message: string;
  created_at: string;
}

export interface SupportEvent {
  id: string;
  type: string;
  body: string | null;
  payload: Record<string, unknown> | null;
  actor_type: "customer" | "staff" | "system";
  actor_id: string | null;
  created_at: string;
}

export interface SupportCase {
  id: string;
  case_no: number;
  dealer_id: string;
  dealer_name: string | null;
  customer_id: string;
  category: SupportCategory;
  status: SupportStatus;
  priority: SupportPriority;
  subject: string;
  description: string;
  language: string;
  service_job_id: string | null;
  part_query: string | null;
  needs_human: boolean;
  assigned_user_id: string | null;
  assigned_name: string | null;
  acknowledged_at: string;
  first_response_at: string | null;
  resolved_at: string | null;
  closed_at: string | null;
  created_at: string;
  updated_at: string;
  events: SupportEvent[];
}

export interface SupportCaseSummary {
  id: string;
  case_no: number;
  customer_id: string;
  customer_name: string;
  customer_phone: string;
  category: SupportCategory;
  status: SupportStatus;
  priority: SupportPriority;
  subject: string;
  language: string;
  service_job_id: string | null;
  needs_human: boolean;
  assigned_user_id: string | null;
  assigned_name: string | null;
  last_event_type: string | null;
  last_event_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface ServiceJobStatus {
  id: string;
  job_no: number;
  job_type: string;
  status: string;
  tractor_model: string;
  registration_no: string | null;
  complaint: string;
  work_done: string | null;
  promised_at: string | null;
  ready_at: string | null;
  created_at: string;
}

export interface PartAvailability {
  part_no: string;
  description: string;
  availability: "in_stock" | "low_stock" | "out_of_stock";
  in_stock: boolean;
}

export interface SupportCaseDetail extends SupportCase {
  customer_name: string;
  customer_phone: string;
  customer_language: string;
  opted_out: boolean;
  service_job: ServiceJobStatus | null;
}

export interface SupportSummary {
  open: number;
  unassigned: number;
  urgent: number;
  needs_human: number;
}

type T = ((key: string) => string) & { has(key: string): boolean };

export function supportLabel(t: T, group: string, value: string | null | undefined): string {
  if (!value) return "";
  const key = `${group}.${value}`;
  return t.has(key) ? t(key) : value;
}
