import type { components } from "@/types/api";

export type HealthCheckResponse = components["schemas"]["HealthCheckResponse"];

const DEFAULT_PUBLIC_API_URL = "http://localhost/api/v1";

export class ApiClientError extends Error {
  public readonly statusCode: number;
  public readonly endpoint: string;

  public constructor(message: string, statusCode: number, endpoint: string) {
    super(message);
    this.name = "ApiClientError";
    this.statusCode = statusCode;
    this.endpoint = endpoint;
  }
}

export function getApiBaseUrl(): string {
  const configured = process.env.NEXT_PUBLIC_API_URL?.trim();
  const base = configured && configured.length > 0 ? configured : DEFAULT_PUBLIC_API_URL;
  return base.replace(/\/+$/, "");
}

export async function apiFetch<TResponse>(
  path: string,
  init?: RequestInit,
): Promise<TResponse> {
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const url = `${getApiBaseUrl()}${normalizedPath}`;

  const response = await fetch(url, {
    ...init,
    headers: {
      Accept: "application/json",
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });

  if (!response.ok) {
    throw new ApiClientError(
      `API request failed with HTTP ${String(response.status)}`,
      response.status,
      normalizedPath,
    );
  }

  return (await response.json()) as TResponse;
}

export async function fetchHealthStatus(signal?: AbortSignal): Promise<HealthCheckResponse> {
  return apiFetch<HealthCheckResponse>("/health/", {
    method: "GET",
    cache: "no-store",
    signal,
  });
}
