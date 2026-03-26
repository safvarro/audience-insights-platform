import { APIError } from "@/lib/api";
import type { StartPipelineResponse } from "@/types/api";

const DEFAULT_TIMEOUT = 30_000;

async function submitPipeline(
  file: File,
  endpoint: string,
): Promise<StartPipelineResponse> {
  const formData = new FormData();
  formData.append("file", file);

  try {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), DEFAULT_TIMEOUT);

    const response = await fetch(endpoint, {
      method: "POST",
      body: formData,
      signal: controller.signal,
      credentials: "include",
    });

    clearTimeout(timeoutId);

    if (!response.ok) {
      const errorBody = await response.json().catch(() => ({}));
      const errorMessage =
        errorBody.message ||
        errorBody.error ||
        `Pipeline request failed: ${response.statusText}`;

      throw new APIError(errorMessage, response.status);
    }

    return response.json();
  } catch (error) {
    if (error instanceof APIError) {
      throw error;
    }

    if (error instanceof TypeError) {
      throw new APIError("Network error: Unable to reach the server", 0, true);
    }

    if (error instanceof DOMException && error.name === "AbortError") {
      throw new APIError("Upload timed out. Please try again.", 408);
    }

    throw new APIError("An unexpected error occurred", 500);
  }
}

export async function runPipeline(
  file: File,
): Promise<StartPipelineResponse> {
  return submitPipeline(file, "/api/pipeline");
}

export async function runLeadScoringPipeline(
  file: File,
): Promise<StartPipelineResponse> {
  return submitPipeline(file, "/api/lead-scoring/start");
}
