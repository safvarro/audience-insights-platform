"use client";

import {
  SegmentCard,
  UploadPipelineDialog,
} from "@/components/dashboard/audiences";
import {
  useCategories,
  useAllCategoryPersonas,
} from "@/hooks/use-audience-data";
import { sortCategories } from "@/lib/utils";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { AlertCircle, Info, Loader2, Users, X } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";

const STORAGE_KEY = "pipeline-processing";

export function AudiencesPageClient() {
  const [isProcessing, setIsProcessing] = useState(() => {
    if (typeof window === "undefined") return false;
    return localStorage.getItem(STORAGE_KEY) === "true";
  });
  const [showBanner, setShowBanner] = useState(false);
  const prevCategoriesLenRef = useRef<number | null>(null);
  const stableCountRef = useRef(0);

  const { data, isLoading, error } = useCategories({
    refetchInterval: isProcessing ? 60000 : false,
  });

  const categories = sortCategories(data?.categories ?? []);

  const handlePipelineSuccess = useCallback(() => {
    localStorage.setItem(STORAGE_KEY, "true");
    setIsProcessing(true);
  }, []);

  // When processing and categories arrive, show banner (keep polling)
  useEffect(() => {
    if (isProcessing && categories.length > 0) {
      setShowBanner(true);
    }
  }, [isProcessing, categories.length]);

  // Detect pipeline completion: categories.length stable for 2 consecutive polls
  useEffect(() => {
    if (!isProcessing || categories.length === 0) {
      prevCategoriesLenRef.current = null;
      stableCountRef.current = 0;
      return;
    }

    const currentLen = categories.length;
    if (prevCategoriesLenRef.current === currentLen) {
      stableCountRef.current += 1;
    } else {
      stableCountRef.current = 0;
    }
    prevCategoriesLenRef.current = currentLen;

    if (stableCountRef.current >= 2) {
      setIsProcessing(false);
      setShowBanner(false);
      localStorage.removeItem(STORAGE_KEY);
    }
  }, [isProcessing, categories.length, data]);

  const personaResults = useAllCategoryPersonas(categories);

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-96">
        <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="mx-40 my-5">
        <div className="flex items-center gap-2 p-4 bg-red-50 text-red-700 rounded-md">
          <AlertCircle className="h-5 w-5" />
          <span>Failed to load audience categories</span>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-40 my-5 space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Audiences</h1>
        <p className="text-muted-foreground mt-1">
          Explore insights and analytics for each audience segment
        </p>
      </div>

      {categories.length === 0 && isProcessing ? (
        <div className="flex flex-col items-center justify-center py-24 text-center">
          <Loader2 className="h-10 w-10 animate-spin text-primary mb-4" />
          <h2 className="text-lg font-semibold mb-1">
            Processing your data
          </h2>
          <p className="text-sm text-muted-foreground max-w-md">
            Your audience data is being analyzed. This may take a few minutes.
          </p>
        </div>
      ) : categories.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-24 text-center">
          <div className="w-12 h-12 rounded-full bg-muted flex items-center justify-center mb-4">
            <Users className="h-6 w-6 text-muted-foreground" />
          </div>
          <h2 className="text-lg font-semibold mb-1">
            No audience segments yet
          </h2>
          <p className="text-sm text-muted-foreground mb-6 max-w-md">
            Upload a CSV file with your audience data to run the AI analysis
            pipeline and generate audience segments.
          </p>
          <UploadPipelineDialog onSuccess={handlePipelineSuccess} />
        </div>
      ) : (
        <>
          {showBanner && (
            <Alert className="border-blue-200 bg-blue-50 text-blue-900 dark:border-blue-800 dark:bg-blue-950 dark:text-blue-100">
              <Info className="h-4 w-4 text-blue-600 dark:text-blue-400" />
              <AlertDescription className="flex items-center justify-between">
                <span>
                  Pipeline still running in background. Data will refresh
                  automatically until processing completes.
                </span>
                <button
                  onClick={() => setShowBanner(false)}
                  className="ml-4 shrink-0 rounded-sm p-0.5 hover:bg-blue-100 dark:hover:bg-blue-900 transition-colors"
                >
                  <X className="h-4 w-4" />
                </button>
              </AlertDescription>
            </Alert>
          )}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {personaResults.map((result) => (
              <SegmentCard
                key={result.category}
                category={result.category}
                personas={result.data}
                isLoading={result.isLoading}
                error={result.error}
              />
            ))}
          </div>
        </>
      )}
    </div>
  );
}
