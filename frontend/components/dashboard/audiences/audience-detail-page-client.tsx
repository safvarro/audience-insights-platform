"use client";

import {
  AIAudienceSection,
  AnalyticsSection,
  DemographicsSection,
  FirmographicsSection,
  OverviewSection,
  SponsorshipSection,
  UploadPipelineDialog,
} from "@/components/dashboard/audiences";
import { Card, CardContent, CardHeader } from "@/components/ui/card";
import { TableSkeleton } from "@/components/ui/data-card";
import { Skeleton } from "@/components/ui/skeleton";
import { ERROR_MESSAGES } from "@/constants/messages";
import { useICPData, usePersonasData, useSegmentICPData } from "@/hooks/use-audience-data";
import { extractB2BData } from "@/lib/transformers/b2b";
import { transformAgeDistribution, transformGenderDistribution } from "@/lib/transformers/demographics";
import { hasFinancialData, hasMaritalStatusData, hasEducationData, hasInterestsData } from "@/lib/card-visibility";
import { getCategoryFromSlug } from "@/lib/api";
import { useEffect, useMemo, useRef, useState } from "react";
import type { DateRange } from "react-day-picker";
import { driver } from "driver.js";
import { useOnboarding } from "@/hooks/use-onboarding";
import {
  baseDriverConfig,
  getAudiencePipelineTourSteps,
  getAudienceAITourSteps,
} from "@/lib/onboarding";

interface AudienceDetailPageClientProps {
  type: string;
}

export function AudienceDetailPageClient({ type }: AudienceDetailPageClientProps) {
  const segment = getCategoryFromSlug(type);

  const [dateRange, setDateRange] = useState<DateRange | undefined>();
  const [selectedPersona, setSelectedPersona] = useState("");

  const {
    data: personasData,
    isLoading: isLoadingPersonas,
    error: personasError,
  } = usePersonasData(segment);

  const { data: segmentIcpData, isLoading: isLoadingSegmentICP } =
    useSegmentICPData(segment);

  const { data: personaIcpData, isLoading: isLoadingPersonaICP } = useICPData(
    segment,
    selectedPersona || null,
  );

  const icpData = selectedPersona ? personaIcpData : segmentIcpData;
  const isLoadingICP = selectedPersona ? isLoadingPersonaICP : isLoadingSegmentICP;
  const effectiveAudience = selectedPersona || (personasData?.length ? personasData[0].name : "");

  const audiences = useMemo(() => {
    if (!Array.isArray(personasData)) return [];
    return personasData.map((persona) => ({
      name: persona.name,
      purchases: persona.purchases,
      revenue: persona.revenue,
      description: persona.description,
    }));
  }, [personasData]);

  const b2bData = useMemo(() => extractB2BData(icpData), [icpData]);

  const hasSelectedAudience = !!effectiveAudience;

  // Check if demographics has data BESIDES stadium distance
  const hasDemographicsWithoutDistance = useMemo(() => {
    const ageData = transformAgeDistribution(icpData);
    const genderData = transformGenderDistribution(icpData);
    return (
      (ageData && ageData.length > 0) ||
      (genderData && genderData.length > 0) ||
      hasFinancialData(icpData) ||
      hasMaritalStatusData(icpData) ||
      hasEducationData(icpData) ||
      hasInterestsData(icpData)
    );
  }, [icpData]);

  const isAIGenerated = segmentIcpData?.persona_generation_source === "ai_generated";

  const onboardingKey = isAIGenerated ? "audiences-ai" : "audiences-pipeline";
  const { shouldShow: shouldShowOnboarding, markDone: markOnboardingDone } =
    useOnboarding(onboardingKey);
  const onboardingTriggered = useRef(false);
  const driverRef = useRef<ReturnType<typeof driver> | null>(null);

  useEffect(() => {
    if (
      !shouldShowOnboarding ||
      onboardingTriggered.current ||
      isLoadingSegmentICP ||
      !segmentIcpData
    ) {
      return;
    }

    const timeout = setTimeout(() => {
      onboardingTriggered.current = true;

      const steps = isAIGenerated
        ? getAudienceAITourSteps()
        : getAudiencePipelineTourSteps();

      const driverObj = driver({
        ...baseDriverConfig,
        steps,
        onDestroyStarted: () => {
          markOnboardingDone();
          driverObj.destroy();
          driverRef.current = null;
        },
      });

      driverRef.current = driverObj;
      driverObj.drive();
    }, 500);

    return () => {
      clearTimeout(timeout);
      if (driverRef.current) {
        driverRef.current.destroy();
        driverRef.current = null;
      }
      if (onboardingTriggered.current) {
        markOnboardingDone();
      }
    };
  }, [
    shouldShowOnboarding,
    isLoadingSegmentICP,
    segmentIcpData,
    isAIGenerated,
    markOnboardingDone,
  ]);

  if ((isLoadingSegmentICP && !segmentIcpData) || (isLoadingPersonas && !personasData)) {
    return (
      <div className="mx-5 lg:mx-14 2xl:mx-40 my-5 space-y-5">
        <div className="flex items-center justify-between">
          <h1 className="text-2xl font-semibold">Segment Insights</h1>
          <UploadPipelineDialog />
        </div>
        <Card>
          <CardHeader><Skeleton className="h-6 w-48" /></CardHeader>
          <CardContent><TableSkeleton rows={5} /></CardContent>
        </Card>
        <Card>
          <CardHeader><Skeleton className="h-6 w-40" /></CardHeader>
          <CardContent>
            <div className="space-y-3">
              {Array.from({ length: 6 }).map((_, i) => (
                <div key={i} className="flex items-center gap-4">
                  <Skeleton className="h-4 w-8" />
                  <Skeleton className="h-5 w-20" />
                  <Skeleton className="h-4 w-32" />
                  <Skeleton className="h-4 w-24" />
                  <Skeleton className="h-4 w-4" />
                  <Skeleton className="h-5 w-14 ml-auto" />
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      </div>
    );
  }

  const hasFirmographicsDistance = Object.keys(b2bData?.firmographics?.distance_from_stadium ?? {}).length > 0;
  const isSuites = segment?.toLowerCase() === "suites";
  const shouldHideDemoDistance = hasFirmographicsDistance || !hasDemographicsWithoutDistance || isSuites;

  // Pass fallback only when hiding due to empty demographics or Suites (not due to firmographics having its own)
  const distanceFallback = (!hasFirmographicsDistance && (!hasDemographicsWithoutDistance || isSuites))
    ? icpData?.stadium_distance_data
    : undefined;

  return (
    <div className="mx-5 lg:mx-14 2xl:mx-40 my-5 space-y-5">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">Segment Insights</h1>
        <UploadPipelineDialog />
      </div>

      {personasError && (
        <ErrorBanner message={ERROR_MESSAGES.failedToLoadAudience} />
      )}

      {isAIGenerated ? (
        <AIAudienceSection
          audiences={audiences}
          isLoadingAudiences={isLoadingPersonas}
          selectedAudience={selectedPersona}
          onSelectAudience={setSelectedPersona}
          segment={segment}
          icpData={icpData}
          isLoading={isLoadingICP}
          segmentIcpData={segmentIcpData}
          isLoadingClusters={isLoadingSegmentICP}
        />
      ) : (
        <>
          <div data-onboarding="audience-overview">
            <OverviewSection
              audiences={audiences}
              isLoadingAudiences={isLoadingPersonas}
              selectedAudience={selectedPersona}
              onSelectAudience={setSelectedPersona}
              icpData={icpData}
              isLoadingICP={isLoadingICP}
              segment={segment}
              dateRange={dateRange}
              onDateRangeChange={setDateRange}
            />
          </div>

          <AnalyticsSection
            hasAudience={hasSelectedAudience}
            isLoading={isLoadingICP}
            selectedAudience={effectiveAudience}
            icpData={icpData}
          />

          {!isSuites && (
            <div data-onboarding="audience-demographics">
              <DemographicsSection
                icpData={icpData}
                isLoading={isLoadingICP}
                hasAudience={hasSelectedAudience}
                hideStadiumDistance={shouldHideDemoDistance}
              />
            </div>
          )}

          <FirmographicsSection
            b2bData={b2bData}
            isLoading={isLoadingICP}
            hasAudience={hasSelectedAudience}
            fallbackStadiumDistance={distanceFallback}
          />

          <SponsorshipSection
            icpData={icpData}
            isLoading={isLoadingICP}
            hasAudience={hasSelectedAudience}
            selectedAudience={effectiveAudience}
          />

          {isSuites && (
            <DemographicsSection
              icpData={icpData}
              isLoading={isLoadingICP}
              hasAudience={hasSelectedAudience}
              hideStadiumDistance={shouldHideDemoDistance}
              title="Decision Maker Demographics"
              compact
            />
          )}
        </>
      )}
    </div>
  );
}

interface ErrorBannerProps {
  message: string;
}

function ErrorBanner({ message }: ErrorBannerProps) {
  return <div className="p-4 bg-red-50 text-red-700 rounded-md">{message}</div>;
}
