// Generated from FastAPI OpenAPI by scripts/generate_farmer_chat_types.py.

export const FARMER_CHAT_PATH = "/v1/farmer/chat";

export type FarmerChatRequest = FarmerChatIn;

export type FarmerChatResponse = FarmerChatOut;

export type FarmerChatIn = {
  message: string;
  language: string;
  history?: Array<FarmerChatTurn>;
};

export type FarmerChatOut = {
  reply: string;
  sources?: Array<FarmerChatSource>;
  audio_url?: string | null;
};

export type FarmerChatSource = {
  title: string;
  url: string;
};

export type FarmerChatTurn = {
  role: "user" | "assistant";
  text: string;
};
