import type { components } from "@/types/api";
import {
  clearAuthTokens,
  getAccessToken,
  getRefreshToken,
  setAccessToken,
} from "@/lib/api/token-storage";

export type HealthCheckResponse = components["schemas"]["HealthCheckResponse"];

type ErrorEnvelope = components["schemas"]["ErrorEnvelope"];
type TokenRefreshResponse = components["schemas"]["TokenRefreshResponse"];

const DEFAULT_PUBLIC_API_URL = "http://localhost/api/v1";

export interface ApiFetchOptions extends RequestInit {
  readonly auth?: boolean;
  readonly skipAuthRefresh?: boolean;
}

export class ApiClientError extends Error {
  public readonly statusCode: number;
  public readonly endpoint: string;
  public readonly code: string;

  public constructor(
    message: string,
    statusCode: number,
    endpoint: string,
    code = "API_ERROR",
  ) {
    super(message);
    this.name = "ApiClientError";
    this.statusCode = statusCode;
    this.endpoint = endpoint;
    this.code = code;
  }
}

export function getApiBaseUrl(): string {
  const configured = process.env.NEXT_PUBLIC_API_URL?.trim();
  const base = configured && configured.length > 0 ? configured : DEFAULT_PUBLIC_API_URL;
  return base.replace(/\/+$/, "");
}

function isErrorEnvelope(value: unknown): value is ErrorEnvelope {
  if (typeof value !== "object" || value === null || !("error" in value)) {
    return false;
  }
  const errorField = (value as { error: unknown }).error;
  if (typeof errorField !== "object" || errorField === null) {
    return false;
  }
  const candidate = errorField as { code?: unknown; message?: unknown };
  return typeof candidate.code === "string" && typeof candidate.message === "string";
}

async function parseApiError(response: Response, endpoint: string): Promise<ApiClientError> {
  const fallbackMessage = `API request failed with HTTP ${String(response.status)}`;
  const fallbackCode = `HTTP_${String(response.status)}`;

  try {
    const rawText = await response.text();
    if (!rawText) {
      return new ApiClientError(fallbackMessage, response.status, endpoint, fallbackCode);
    }
    const parsed: unknown = JSON.parse(rawText);
    if (isErrorEnvelope(parsed)) {
      return new ApiClientError(
        parsed.error.message,
        response.status,
        endpoint,
        parsed.error.code,
      );
    }
  } catch {
    // Non-JSON response body (for example, an HTML 502 page from Nginx).
  }

  return new ApiClientError(fallbackMessage, response.status, endpoint, fallbackCode);
}

let inFlightRefresh: Promise<string | null> | null = null;

async function refreshAccessToken(): Promise<string | null> {
  if (typeof window === "undefined") {
    return null;
  }
  if (inFlightRefresh) {
    return inFlightRefresh;
  }

  const refreshToken = getRefreshToken();
  if (!refreshToken) {
    clearAuthTokens();
    return null;
  }

  inFlightRefresh = (async () => {
    try {
      const response = await fetch(`${getApiBaseUrl()}/auth/refresh/`, {
        method: "POST",
        headers: {
          Accept: "application/json",
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ refresh: refreshToken }),
      });

      if (response.status === 400 || response.status === 401) {
        clearAuthTokens();
        return null;
      }

      if (!response.ok) {
        return null;
      }

      const payload = (await response.json()) as Partial<TokenRefreshResponse>;
      if (typeof payload.access !== "string" || payload.access.length === 0) {
        clearAuthTokens();
        return null;
      }

      setAccessToken(payload.access);
      return payload.access;
    } catch {
      // Do not log the user out on transient network errors.
      return null;
    } finally {
      inFlightRefresh = null;
    }
  })();

  return inFlightRefresh;
}

export async function apiFetch<TResponse>(
  path: string,
  options?: ApiFetchOptions,
): Promise<TResponse> {
  const { auth = false, skipAuthRefresh = false, ...init } = options ?? {};
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const url = `${getApiBaseUrl()}${normalizedPath}`;

  const headers = new Headers(init.headers);
  if (!headers.has("Accept")) {
    headers.set("Accept", "application/json");
  }
  const isFormData = typeof FormData !== "undefined" && init.body instanceof FormData;
  if (init.body !== undefined && !isFormData && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (auth) {
    const accessToken = getAccessToken();
    if (accessToken) {
      headers.set("Authorization", `Bearer ${accessToken}`);
    }
  }

  let response: Response;
  try {
    response = await fetch(url, {
      ...init,
      headers,
    });
  } catch (error) {
    if (error instanceof Error && error.name === "AbortError") {
      throw error;
    }
    throw new ApiClientError(
      "Unable to reach the PulseSeat API server.",
      0,
      normalizedPath,
      "NETWORK_ERROR",
    );
  }

  if (response.status === 401 && auth && !skipAuthRefresh) {
    const refreshedToken = await refreshAccessToken();
    if (refreshedToken) {
      return apiFetch<TResponse>(normalizedPath, {
        ...init,
        auth: true,
        skipAuthRefresh: true,
      });
    }
  }

  if (!response.ok) {
    throw await parseApiError(response, normalizedPath);
  }

  if (response.status === 204 || response.status === 205) {
    return undefined as TResponse;
  }

  const rawText = await response.text();
  if (!rawText) {
    return undefined as TResponse;
  }

  return JSON.parse(rawText) as TResponse;
}

export async function fetchHealthStatus(signal?: AbortSignal): Promise<HealthCheckResponse> {
  return apiFetch<HealthCheckResponse>("/health/", {
    method: "GET",
    cache: "no-store",
    signal,
  });
}