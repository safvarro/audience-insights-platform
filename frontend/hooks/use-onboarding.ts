"use client";

import { useState, useCallback, useEffect } from "react";

export function useOnboarding(key: string) {
  const [shouldShow, setShouldShow] = useState(false);

  useEffect(() => {
    const done = localStorage.getItem(`onboarding_${key}_done`);
    setShouldShow(!done);
  }, [key]);

  const markDone = useCallback(() => {
    localStorage.setItem(`onboarding_${key}_done`, "true");
    setShouldShow(false);
  }, [key]);

  return { shouldShow, markDone };
}
