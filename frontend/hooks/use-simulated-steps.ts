import { useState, useRef, useCallback, useEffect } from "react";

type Phase = "idle" | "running" | "completing" | "success" | "error";

interface SimulatedProgressConfig {
  totalDuration: number;
  maxProgress: number;
  stepThresholds: number[];
  completionDuration?: number;
}

function easeOutCubic(t: number): number {
  return 1 - Math.pow(1 - t, 3);
}

function clamp(value: number, min: number, max: number): number {
  return Math.min(Math.max(value, min), max);
}

export function useSimulatedSteps(config: SimulatedProgressConfig) {
  const { totalDuration, maxProgress, stepThresholds, completionDuration = 800 } = config;

  const [progress, setProgress] = useState(0);
  const [currentStep, setCurrentStep] = useState(0);
  const [phase, setPhase] = useState<Phase>("idle");
  const [errorMessage, setErrorMessage] = useState("");

  const startTimeRef = useRef(0);
  const progressRef = useRef(0);
  const completionStartRef = useRef(0);
  const completionFromRef = useRef(0);
  const deferredCompletionRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const deriveStep = useCallback(
    (p: number) => {
      let step = 0;
      for (let i = stepThresholds.length - 1; i >= 0; i--) {
        if (p >= stepThresholds[i]) {
          step = i;
          break;
        }
      }
      return step;
    },
    [stepThresholds],
  );

  // Main progress animation: runs while phase === "running"
  useEffect(() => {
    if (phase !== "running") return;

    const interval = setInterval(() => {
      const elapsed = performance.now() - startTimeRef.current;
      const t = clamp(elapsed / totalDuration, 0, 1);
      const p = easeOutCubic(t) * maxProgress;

      progressRef.current = p;
      setProgress(p);
      setCurrentStep(deriveStep(p));

      if (t >= 1) clearInterval(interval);
    }, 50);

    return () => clearInterval(interval);
  }, [phase, totalDuration, maxProgress, deriveStep]);

  // Completion animation: runs while phase === "completing"
  useEffect(() => {
    if (phase !== "completing") return;

    const interval = setInterval(() => {
      const elapsed = performance.now() - completionStartRef.current;
      const t = clamp(elapsed / completionDuration, 0, 1);
      const p = completionFromRef.current + (100 - completionFromRef.current) * t;

      progressRef.current = p;
      setProgress(p);
      setCurrentStep(deriveStep(p));

      if (t >= 1) {
        clearInterval(interval);
        setTimeout(() => setPhase("success"), 300);
      }
    }, 16);

    return () => clearInterval(interval);
  }, [phase, completionDuration, deriveStep]);

  const start = useCallback(() => {
    progressRef.current = 0;
    setProgress(0);
    setCurrentStep(0);
    setErrorMessage("");
    startTimeRef.current = performance.now();
    setPhase("running");
  }, []);

  const clearDeferred = () => {
    if (deferredCompletionRef.current) {
      clearTimeout(deferredCompletionRef.current);
      deferredCompletionRef.current = null;
    }
  };

  const completeSuccess = useCallback(() => {
    const doComplete = () => {
      completionFromRef.current = progressRef.current;
      completionStartRef.current = performance.now();
      setPhase("completing");
    };

    // Show at least 3s of progress so the animation doesn't look jarring,
    // then jump straight to completion. The old 3-min deferral was designed
    // for a synchronous call; with async QStash the job can finish in seconds.
    const MIN_VISIBLE_MS = 3_000;
    const elapsed = performance.now() - startTimeRef.current;
    if (elapsed < MIN_VISIBLE_MS) {
      deferredCompletionRef.current = setTimeout(doComplete, MIN_VISIBLE_MS - elapsed);
    } else {
      doComplete();
    }
  }, []);

  const completeError = useCallback((msg: string) => {
    clearDeferred();
    setErrorMessage(msg);
    setPhase("error");
  }, []);

  const reset = useCallback(() => {
    clearDeferred();
    progressRef.current = 0;
    setProgress(0);
    setCurrentStep(0);
    setPhase("idle");
    setErrorMessage("");
  }, []);

  // Expose "running" for both "running" and "completing" to keep the public API unchanged
  const publicPhase = phase === "completing" ? "running" : phase;

  return { progress, currentStep, phase: publicPhase, errorMessage, start, completeSuccess, completeError, reset };
}
