"use client";

import { useRef, useEffect, useState } from "react";
import { ArrowUp, Mic, Loader2, X, Check } from "lucide-react";
import { toast } from "sonner";
import { useSpeechToText } from "@/hooks/use-speech-to-text";
import { AudioWaveform } from "./audio-waveform";

const TOOLTIP_KEY = "ai-chat-mic-tooltip-seen";
const TOOLTIP_DURATION = 7000;

interface ChatInputProps {
  value: string;
  onChange: (value: string) => void;
  onSend: () => void;
  onKeyDown: (e: React.KeyboardEvent) => void;
}

export function ChatInput({ value, onChange, onSend, onKeyDown }: ChatInputProps) {
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const fadeTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const [showTooltip, setShowTooltip] = useState(() => {
    if (typeof window === "undefined") return false;
    return !localStorage.getItem(TOOLTIP_KEY);
  });
  const [isVisible, setIsVisible] = useState(false);

  const {
    isRecording,
    isTranscribing,
    error,
    errorId,
    analyserRef,
    startRecording,
    stopRecording,
    cancelRecording,
  } = useSpeechToText({
    onTranscription: (text) => {
      onChange(value ? `${value} ${text}` : text);
      textareaRef.current?.focus();
    },
  });

  // Show toast on speech-to-text errors (errorId ensures duplicate messages still trigger)
  useEffect(() => {
    if (error) {
      toast.error(error);
    }
  }, [error, errorId]);

  // Fade in on mount
  useEffect(() => {
    if (!showTooltip) return;
    const rafId = requestAnimationFrame(() => setIsVisible(true));
    return () => cancelAnimationFrame(rafId);
  }, [showTooltip]);

  // Auto-close after TOOLTIP_DURATION
  useEffect(() => {
    if (!showTooltip) return;
    const timer = setTimeout(() => {
      setIsVisible(false);
      fadeTimerRef.current = setTimeout(() => {
        setShowTooltip(false);
        localStorage.setItem(TOOLTIP_KEY, "true");
      }, 200);
    }, TOOLTIP_DURATION);
    return () => {
      clearTimeout(timer);
      if (fadeTimerRef.current) clearTimeout(fadeTimerRef.current);
    };
  }, [showTooltip]);

  const dismissTooltip = () => {
    setIsVisible(false);
    fadeTimerRef.current = setTimeout(() => {
      setShowTooltip(false);
      localStorage.setItem(TOOLTIP_KEY, "true");
    }, 200);
  };

  useEffect(() => {
    const textarea = textareaRef.current;
    if (!textarea) return;
    textarea.style.height = "auto";
    textarea.style.height = Math.min(textarea.scrollHeight, 150) + "px";
  }, [value]);

  return (
    <div className="max-w-3xl mx-auto w-full px-4 pb-4">
      <div className="rounded-2xl border bg-white shadow-sm flex items-center gap-2 px-4 py-3">
        {isRecording ? (
          <>
            {/* Waveform replaces textarea */}
            <div className="flex-1 flex items-center h-[36px]">
              <AudioWaveform analyserRef={analyserRef} />
            </div>

            {/* Cancel button (replaces mic) */}
            <div className="relative group">
              <button
                onClick={cancelRecording}
                className="flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center transition-colors cursor-pointer bg-gray-100 text-gray-600 hover:bg-gray-200"
                aria-label="Cancel"
              >
                <X className="w-4 h-4" />
              </button>
              <div className="absolute bottom-full left-1/2 -translate-x-1/2 mb-2 px-3 py-1.5 bg-gray-900 text-white text-sm rounded-lg whitespace-nowrap opacity-0 pointer-events-none group-hover:opacity-100 transition-opacity duration-200">
                Cancel
                <div className="absolute top-full left-1/2 -translate-x-1/2 w-0 h-0 border-l-[5px] border-l-transparent border-r-[5px] border-r-transparent border-t-[5px] border-t-gray-900" />
              </div>
            </div>

            {/* Dictate button (replaces send) */}
            <div className="relative group">
              <button
                onClick={stopRecording}
                className="flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center transition-colors cursor-pointer bg-primary text-primary-foreground hover:bg-primary/90"
                aria-label="Done"
              >
                <Check className="w-4 h-4" />
              </button>
              <div className="absolute bottom-full left-1/2 -translate-x-1/2 mb-2 px-3 py-1.5 bg-gray-900 text-white text-sm rounded-lg whitespace-nowrap opacity-0 pointer-events-none group-hover:opacity-100 transition-opacity duration-200">
                Done
                <div className="absolute top-full left-1/2 -translate-x-1/2 w-0 h-0 border-l-[5px] border-l-transparent border-r-[5px] border-r-transparent border-t-[5px] border-t-gray-900" />
              </div>
            </div>
          </>
        ) : isTranscribing ? (
          <>
            {/* Transcribing placeholder */}
            <span className="flex-1 text-sm text-muted-foreground">
              Transcribing...
            </span>
            <div className="flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center bg-gray-200 text-gray-400">
              <Loader2 className="w-4 h-4 animate-spin" />
            </div>
          </>
        ) : (
          <>
            {/* Idle: textarea + mic + send (current behavior) */}
            <textarea
              ref={textareaRef}
              value={value}
              onChange={(e) => onChange(e.target.value)}
              onKeyDown={onKeyDown}
              placeholder="Message Audience AI..."
              rows={1}
              className="flex-1 resize-none text-sm leading-relaxed bg-transparent outline-none placeholder:text-muted-foreground max-h-[150px]"
            />
            <div className="relative">
              <button
                onClick={startRecording}
                className="flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center transition-colors cursor-pointer bg-gray-100 text-gray-600 hover:bg-gray-200"
                aria-label="Start voice input"
              >
                <Mic className="w-4 h-4" />
              </button>

              {showTooltip && (
                <div
                  className={`absolute bottom-full right-0 mb-3 w-56 rounded-lg bg-gray-900 text-white shadow-lg transition-opacity duration-200 ${
                    isVisible ? "opacity-100" : "opacity-0"
                  }`}
                >
                  {/* Progress bar */}
                  <div className="h-1 w-full overflow-hidden rounded-t-lg">
                    <div
                      className="h-full bg-white/40 rounded-t-lg"
                      style={{
                        width: isVisible ? "0%" : "100%",
                        transition: isVisible
                          ? `width ${TOOLTIP_DURATION}ms linear`
                          : "none",
                      }}
                    />
                  </div>

                  <div className="flex items-start gap-2 px-3 py-2">
                    <span className="text-xs leading-relaxed">
                      You can also use your voice to chat!
                    </span>
                    <button
                      onClick={dismissTooltip}
                      className="flex-shrink-0 mt-0.5 text-gray-400 hover:text-white transition-colors cursor-pointer"
                      aria-label="Dismiss"
                    >
                      <X className="w-3 h-3" />
                    </button>
                  </div>

                  {/* Arrow pointing down to mic button */}
                  <div className="absolute top-full right-3.5 w-0 h-0 border-l-[6px] border-l-transparent border-r-[6px] border-r-transparent border-t-[6px] border-t-gray-900" />
                </div>
              )}
            </div>
            <button
              onClick={onSend}
              disabled={!value.trim()}
              className="flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center transition-colors disabled:bg-gray-200 disabled:text-gray-400 disabled:cursor-not-allowed bg-primary text-primary-foreground hover:bg-primary/90 cursor-pointer"
            >
              <ArrowUp className="w-4 h-4" />
            </button>
          </>
        )}
      </div>
    </div>
  );
}
