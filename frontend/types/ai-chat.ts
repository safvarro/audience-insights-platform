export type Message = {
  role: "user" | "assistant";
  content: string;
};

export type SuggestedPrompt = {
  icon: string;
  title: string;
  prompt: string;
};

export type ChatRequest = {
  session_id: string;
  message: string;
};

export type ChatResponse = {
  session_id: string;
  reply: string;
  timestamp: string;
};

export type ChatSession = {
  id: number;
  session_id: string;
  title: string | null;
  created_at: string;
  updated_at: string;
};

export type ChatSessionsResponse = {
  clerk_user_id: string;
  total: number;
  sessions: ChatSession[];
};

export type ChatSessionDetailResponse = {
  id: number;
  session_id: string;
  title: string | null;
  created_at: string;
  updated_at: string;
  message_count: number;
  messages: Array<{
    role: "user" | "assistant";
    content: string;
    created_at: string;
  }>;
};

export type OnboardingChatResponse = {
  session_id: string;
  reply: string;
  timestamp: string;
  status: "onboarding" | "completed";
};

export type ThinkingEvent = {
  type: "tool_call" | "tool_result";
  tool: string;    // raw snake_case name from backend, e.g. "trait_search"
  label: string;   // human-readable, translated via TOOL_LABEL_MAP
  status: "running" | "done";
};

export type StreamingState = {
  content: string;          // accumulated token text
  thinking: ThinkingEvent[];
  isStreaming: boolean;
  ttft_ms: number | null;   // time-to-first-token in ms; null until ttft event arrives
};
