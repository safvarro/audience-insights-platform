"use client";

import { useEffect, useRef, useState } from "react";
import type { StreamingState, ThinkingEvent } from "@/types/ai-chat";

// ─── Pure helpers (exported for tests) ───────────────────────────────────────

const TOOL_LABEL_MAP: Record<string, string> = {
  trait_search: "Searching audience traits",
  generate_icp: "Building your ICP",
  generate_leads: "Building lead recommendations",
  entity_enrich: "Enriching contact profiles",
  get_icp_info: "Reading ICP details",
  get_category_analytics: "Analyzing category",
  export_to_csv: "Preparing CSV export",
};

export function humanizeToolName(snake: string): string {
  return snake.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

export function resolveThinkingLabel(tool: string): string {
  return TOOL_LABEL_MAP[tool] ?? humanizeToolName(tool);
}

export function formatTtft(ms: number): string {
  return ms < 1000 ? `${ms}ms` : `${(ms / 1000).toFixed(2)}s`;
}

type RawSSEEvent = { event: string; data: Record<string, unknown> };

export function parseSSEChunk(raw: string): RawSSEEvent[] {
  const events: RawSSEEvent[] = [];
  const frames = raw.split("\n\n");
  for (const frame of frames) {
    if (!frame.trim()) continue;
    let event = "";
    let dataStr = "";
    for (const line of frame.split("\n")) {
      if (line.startsWith("event: ")) event = line.slice(7).trim();
      if (line.startsWith("data: ")) dataStr = line.slice(6).trim();
    }
    if (!event || !dataStr) continue;
    try {
      events.push({ event, data: JSON.parse(dataStr) as Record<string, unknown> });
    } catch {
      // malformed JSON — skip frame
    }
  }
  return events;
}

// ─── Hook ────────────────────────────────────────────────────────────────────

const IDLE_STATE: StreamingState = {
  content: "",
  thinking: [],
  isStreaming: false,
  ttft_ms: null,
};

interface UseStreamingMessageOptions {
  sessionId: string | null;
  message: string | null; // null = idle; non-null triggers a stream
  onDone: (content: string, sessionId: string) => void;
  onError: (message: string) => void;
}

export function useStreamingMessage({
  sessionId,
  message,
  onDone,
  onError,
}: UseStreamingMessageOptions): StreamingState {
  const [state, setState] = useState<StreamingState>(IDLE_STATE);
  const abortRef = useRef<AbortController | null>(null);
  // Keep callbacks in refs so the effect doesn't need them as dependencies
  const onDoneRef = useRef(onDone);
  const onErrorRef = useRef(onError);
  onDoneRef.current = onDone;
  onErrorRef.current = onError;

  useEffect(() => {
    if (!message || !sessionId) {
      setState(IDLE_STATE);
      return;
    }

    setState({ content: "", thinking: [], isStreaming: true, ttft_ms: null });

    const controller = new AbortController();
    abortRef.current = controller;

    let accumulatedContent = "";

    async function run() {
      try {
        const response = await fetch("/api/chat/stream", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ session_id: sessionId, message }),
          signal: controller.signal,
          credentials: "include",
        });

        if (!response.ok || !response.body) {
          const errText = await response.text().catch(() => response.statusText);
          onErrorRef.current(errText || "Stream request failed");
          setState((prev) => ({ ...prev, isStreaming: false }));
          return;
        }

        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;

          buffer += decoder.decode(value, { stream: true });

          // Only process up to the last complete double-newline boundary
          const lastDouble = buffer.lastIndexOf("\n\n");
          if (lastDouble === -1) continue;

          const toProcess = buffer.slice(0, lastDouble + 2);
          buffer = buffer.slice(lastDouble + 2);

          for (const { event, data } of parseSSEChunk(toProcess)) {
            if (event === "ttft") {
              setState((prev) => ({ ...prev, ttft_ms: data.ttft_ms as number }));
            } else if (event === "thinking") {
              const type = data.type as string;
              const tool = data.tool as string;
              if (type === "tool_call") {
                const newEvent: ThinkingEvent = {
                  type: "tool_call",
                  tool,
                  label: resolveThinkingLabel(tool),
                  status: "running",
                };
                setState((prev) => ({
                  ...prev,
                  thinking: [...prev.thinking, newEvent],
                }));
              } else if (type === "tool_result") {
                setState((prev) => ({
                  ...prev,
                  thinking: prev.thinking.map((t) =>
                    t.tool === tool ? { ...t, status: "done" as const } : t,
                  ),
                }));
              }
            } else if (event === "token") {
              const chunk = data.content as string;
              accumulatedContent += chunk;
              setState((prev) => ({ ...prev, content: prev.content + chunk }));
            } else if (event === "done") {
              setState((prev) => ({ ...prev, isStreaming: false }));
              onDoneRef.current(accumulatedContent, data.session_id as string);
              return;
            } else if (event === "error") {
              setState((prev) => ({ ...prev, isStreaming: false }));
              onErrorRef.current(data.message as string);
              return;
            }
          }
        }
      } catch (err) {
        if (err instanceof DOMException && err.name === "AbortError") return;
        const msg = err instanceof Error ? err.message : "Stream failed";
        onErrorRef.current(msg);
        setState((prev) => ({ ...prev, isStreaming: false }));
      }
    }

    run();

    return () => {
      controller.abort();
    };
  }, [message, sessionId]);

  return state;
}
