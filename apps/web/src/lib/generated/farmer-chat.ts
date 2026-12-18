// Generated from FastAPI OpenAPI by scripts/generate_farmer_chat_types.py.

export const FARMER_CHAT_PATH = "/v1/farmer/chat";

export const FARMER_CHAT_CONSENT_PATH = "/v1/farmer/interests/{interest_id}/consent";

export type FarmerChatConsentRequest = InterestConsentIn;

export type FarmerChatConsentResponse = InterestOut;

export type FarmerChatRequest = FarmerChatIn;

export type FarmerChatResponse = FarmerChatOut;

export type FarmerChatIn = {
  message: string;
  language: string;
  history?: Array<FarmerChatTurn>;
};

export type FarmerChatInterest = {
  id: string;
  model: string;
  timeline: "now" | "1_3_months" | "3_6_months" | "later";
  consent_text: string;
  consent_version: string;
  consent_language: string;
};

export type FarmerChatOut = {
  reply: string;
  sources?: Array<FarmerChatSource>;
  audio_url?: string | null;
  buying_interest?: FarmerChatInterest | null;
};

export type FarmerChatSource = {
  title: string;
  url: string;
};

export type FarmerChatTurn = {
  role: "user" | "assistant";
  text: string;
};

export type InterestConsentIn = {
  consent_granted: true;
  consent_version: string;
  consent_language: string;
};

export type InterestOut = {
  id: string;
  status: string;
  model_hint?: string | null;
  brand_hint: string | null;
  hp_min: number | null;
  hp_max: number | null;
  timeline: string;
  notes: string | null;
  reroute_count: number;
  dealer_name: string | null;
  dealer_phone: string | null;
  created_at: string;
};
