import type { components } from "@/types/api";
import { apiFetch } from "@/lib/api/client";

export type AuthTokensResponse = components["schemas"]["AuthTokensResponse"];
export type CheckoutRequest = components["schemas"]["CheckoutRequestRequest"];
export type CreateReservationRequest = components["schemas"]["CreateReservationRequestRequest"];
export type EventSeatMapResponse = components["schemas"]["EventSeatMapResponse"];
export type EventSummary = components["schemas"]["EventSummary"];
export type LoginRequest = components["schemas"]["LoginRequestRequest"];
export type OrderResponse = components["schemas"]["OrderResponse"];
export type PaginatedEventList = components["schemas"]["PaginatedEventList"];
export type PaymentProvider = components["schemas"]["PaymentProviderEnum"];
export type RegisterRequest = components["schemas"]["RegisterRequestRequest"];
export type RegisterRole = components["schemas"]["RegisterRequestRoleEnum"];
export type ReservationResponse = components["schemas"]["ReservationResponse"];
export type SeatItem = components["schemas"]["SeatItem"];
export type SeatStatus = components["schemas"]["SeatStatusEnum"];
export type TokenRefreshResponse = components["schemas"]["TokenRefreshResponse"];
export type UserProfile = components["schemas"]["UserProfile"];

export interface FetchEventsParams {
  readonly page?: number;
  readonly pageSize?: number;
}

export function createIdempotencyKey(): string {
  if (typeof globalThis.crypto?.randomUUID === "function") {
    return globalThis.crypto.randomUUID();
  }
  const timestamp = Date.now().toString(36);
  const randomPart = Math.random().toString(36).slice(2, 12);
  return `ps-${timestamp}-${randomPart}`;
}

export function login(payload: LoginRequest): Promise<AuthTokensResponse> {
  return apiFetch<AuthTokensResponse>("/auth/login/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function register(payload: RegisterRequest): Promise<AuthTokensResponse> {
  return apiFetch<AuthTokensResponse>("/auth/register/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function fetchCurrentUser(signal?: AbortSignal): Promise<UserProfile> {
  return apiFetch<UserProfile>("/auth/me/", {
    method: "GET",
    auth: true,
    signal,
  });
}

export function requestTokenRefresh(refresh: string): Promise<TokenRefreshResponse> {
  return apiFetch<TokenRefreshResponse>("/auth/refresh/", {
    method: "POST",
    body: JSON.stringify({ refresh }),
  });
}

export function fetchEvents(
  params?: FetchEventsParams,
  signal?: AbortSignal,
): Promise<PaginatedEventList> {
  const search = new URLSearchParams();
  if (params?.page !== undefined) {
    search.set("page", String(params.page));
  }
  if (params?.pageSize !== undefined) {
    search.set("page_size", String(params.pageSize));
  }
  const query = search.toString();
  const path = query ? `/events/?${query}` : "/events/";

  return apiFetch<PaginatedEventList>(path, {
    method: "GET",
    signal,
  });
}

export function fetchEventById(eventId: string, signal?: AbortSignal): Promise<EventSummary> {
  return apiFetch<EventSummary>(`/events/${encodeURIComponent(eventId)}/`, {
    method: "GET",
    signal,
  });
}

export function fetchEventSeatMap(
  eventId: string,
  signal?: AbortSignal,
): Promise<EventSeatMapResponse> {
  return apiFetch<EventSeatMapResponse>(`/events/${encodeURIComponent(eventId)}/seats/`, {
    method: "GET",
    signal,
  });
}

export function createReservation(
  eventId: string,
  payload: CreateReservationRequest,
): Promise<ReservationResponse> {
  return apiFetch<ReservationResponse>(`/events/${encodeURIComponent(eventId)}/reservations/`, {
    method: "POST",
    auth: true,
    body: JSON.stringify(payload),
  });
}

export function fetchMyReservations(signal?: AbortSignal): Promise<ReservationResponse[]> {
  return apiFetch<ReservationResponse[]>("/reservations/me/", {
    method: "GET",
    auth: true,
    signal,
  });
}

export function cancelReservation(reservationId: string): Promise<ReservationResponse> {
  return apiFetch<ReservationResponse>(`/reservations/${encodeURIComponent(reservationId)}/`, {
    method: "DELETE",
    auth: true,
  });
}

export function createCheckout(
  payload: CheckoutRequest,
  idempotencyKey: string,
): Promise<OrderResponse> {
  const normalizedKey = idempotencyKey.trim();
  if (normalizedKey.length < 1 || normalizedKey.length > 128) {
    throw new Error("Idempotency-Key must be between 1 and 128 characters.");
  }

  return apiFetch<OrderResponse>("/checkout/", {
    method: "POST",
    auth: true,
    headers: {
      "Idempotency-Key": normalizedKey,
    },
    body: JSON.stringify(payload),
  });
}