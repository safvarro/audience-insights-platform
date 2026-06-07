"use client";

import { useCallback, useEffect, useRef, useState } from "react";

export function useExpandableCard() {
  const [isExpanded, setIsExpanded] = useState(false);
  const cardRef = useRef<HTMLDivElement>(null);
  const scrollTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const isSnappingRef = useRef(false);

  const centerCard = useCallback(() => {
    if (!cardRef.current || isSnappingRef.current) return;

    const rect = cardRef.current.getBoundingClientRect();
    const viewportHeight = window.innerHeight;

    // Check if card is visible at all
    if (rect.bottom <= 0 || rect.top >= viewportHeight) return;

    // Only snap if at least 40% of the card is visible
    const visibleTop = Math.max(0, rect.top);
    const visibleBottom = Math.min(viewportHeight, rect.bottom);
    const visibleHeight = visibleBottom - visibleTop;
    if (visibleHeight / rect.height < 0.65) return;

    // Check if already reasonably centered
    const cardCenter = rect.top + rect.height / 2;
    const viewportCenter = viewportHeight / 2;
    const offset = Math.abs(cardCenter - viewportCenter);
    if (offset < viewportHeight * 0.05) return;

    isSnappingRef.current = true;
    cardRef.current.scrollIntoView({ behavior: "smooth", block: "center" });

    // Reset snapping flag after animation completes
    setTimeout(() => {
      isSnappingRef.current = false;
    }, 600);
  }, []);

  const toggle = useCallback(() => {
    setIsExpanded((prev) => {
      const next = !prev;
      if (next && cardRef.current) {
        setTimeout(() => {
          isSnappingRef.current = true;
          cardRef.current?.scrollIntoView({
            behavior: "smooth",
            block: "center",
          });
          setTimeout(() => {
            isSnappingRef.current = false;
          }, 600);
        }, 50);
      }
      return next;
    });
  }, []);

  // Auto-center on scroll stop when expanded
  useEffect(() => {
    if (!isExpanded) return;

    const onScroll = () => {
      // Ignore scroll events caused by our own snapping
      if (isSnappingRef.current) return;

      if (scrollTimeoutRef.current) {
        clearTimeout(scrollTimeoutRef.current);
      }

      scrollTimeoutRef.current = setTimeout(() => {
        centerCard();
      }, 200);
    };

    window.addEventListener("scroll", onScroll, { passive: true });

    return () => {
      window.removeEventListener("scroll", onScroll);
      if (scrollTimeoutRef.current) {
        clearTimeout(scrollTimeoutRef.current);
      }
    };
  }, [isExpanded, centerCard]);

  return { isExpanded, toggle, cardRef };
}
