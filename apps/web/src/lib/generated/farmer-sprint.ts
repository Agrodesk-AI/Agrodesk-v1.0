// Generated from FastAPI OpenAPI by scripts/generate_farmer_sprint_types.py.

export const FARMER_APPEAL_PATH = "/v1/farmer/appeal";

export const ADMIN_APPEALS_PATH = "/v1/admin/farmers/appeals";

export const ADMIN_APPEAL_DECISION_PATH = "/v1/admin/farmers/appeals/{appeal_id}/decide";

export type AppealIn = {
  reason: string;
};

export type AppealOut = {
  id: string;
  reason: string;
  farmer_status: string;
  decision: "reinstate" | "uphold" | null;
  review_note: string | null;
  reviewed_at: string | null;
  created_at: string;
};

export type AppealReceipt = {
  status: string;
  appeal_received?: true;
};

export type AdminAppealOut = {
  id: string;
  reason: string;
  farmer_status: string;
  decision: "reinstate" | "uphold" | null;
  review_note: string | null;
  reviewed_at: string | null;
  created_at: string;
  farmer_name: string;
};

export type AppealDecisionIn = {
  decision: "reinstate" | "uphold";
  note: string;
};
