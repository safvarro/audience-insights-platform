const EXTERNAL_API_BASE = process.env.EXTERNAL_API_BASE_URL!;
const API_AUTH_USERNAME = process.env.API_AUTH_USERNAME!;
const API_AUTH_PASSWORD = process.env.API_AUTH_PASSWORD!;

interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: string;
  expires_at: string;
}

let cachedToken: string | null = null;
let tokenExpiresAt: number = 0;

// Refresh 5 minutes before actual expiry to avoid race conditions
const REFRESH_BUFFER_MS = 5 * 60 * 1000;

function isTokenValid(): boolean {
  return cachedToken !== null && Date.now() < tokenExpiresAt - REFRESH_BUFFER_MS;
}

async function fetchNewToken(): Promise<string> {
  const response = await fetch(`${EXTERNAL_API_BASE}/api/auth/token`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      username: API_AUTH_USERNAME,
      password: API_AUTH_PASSWORD,
    }),
  });

  if (!response.ok) {
    const errorBody = await response.text();
    throw new Error(`Auth token request failed (${response.status}): ${errorBody}`);
  }

  const data: TokenResponse = await response.json();

  cachedToken = data.access_token;
  tokenExpiresAt = new Date(data.expires_at).getTime();

  return cachedToken;
}

async function refreshToken(): Promise<string> {
  if (!cachedToken) {
    return fetchNewToken();
  }

  const response = await fetch(`${EXTERNAL_API_BASE}/api/auth/refresh`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${cachedToken}`,
    },
  });

  if (!response.ok) {
    // If refresh fails, get a brand new token
    cachedToken = null;
    tokenExpiresAt = 0;
    return fetchNewToken();
  }

  const data: TokenResponse = await response.json();

  cachedToken = data.access_token;
  tokenExpiresAt = new Date(data.expires_at).getTime();

  return cachedToken;
}

/**
 * Returns a valid JWT access token for the backend API.
 * Caches in-memory and auto-refreshes before expiry.
 */
export async function getAccessToken(): Promise<string> {
  if (isTokenValid()) {
    return cachedToken!;
  }

  // Token expired or near expiry — try refresh first, fallback to new login
  if (cachedToken) {
    return refreshToken();
  }

  return fetchNewToken();
}

/**
 * Fetch wrapper that automatically injects JWT Authorization header
 * for all requests to the backend API.
 */
export async function backendFetch(
  url: string | URL,
  init?: RequestInit,
): Promise<Response> {
  const accessToken = await getAccessToken();
  const headers = new Headers(init?.headers);
  headers.set("Authorization", `Bearer ${accessToken}`);

  return fetch(url, { ...init, headers });
}
