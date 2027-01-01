export interface AuthTokenPair {
  readonly access: string;
  readonly refresh: string;
}

type AuthClearedListener = () => void;

const ACCESS_TOKEN_KEY = "pulseseat.access_token";
const REFRESH_TOKEN_KEY = "pulseseat.refresh_token";

const authClearedListeners = new Set<AuthClearedListener>();

function isBrowser(): boolean {
  return typeof window !== "undefined";
}

function readKey(key: string): string | null {
  if (!isBrowser()) {
    return null;
  }
  try {
    return window.localStorage.getItem(key);
  } catch {
    return null;
  }
}

function writeKey(key: string, value: string): void {
  if (!isBrowser()) {
    return;
  }
  try {
    window.localStorage.setItem(key, value);
  } catch {
    // Ignore storage quota or privacy-mode errors.
  }
}

function removeKey(key: string): void {
  if (!isBrowser()) {
    return;
  }
  try {
    window.localStorage.removeItem(key);
  } catch {
    // Ignore storage errors.
  }
}

export function getAccessToken(): string | null {
  return readKey(ACCESS_TOKEN_KEY);
}

export function getRefreshToken(): string | null {
  return readKey(REFRESH_TOKEN_KEY);
}

export function setAccessToken(accessToken: string): void {
  writeKey(ACCESS_TOKEN_KEY, accessToken);
}

export function setAuthTokens(tokens: AuthTokenPair): void {
  writeKey(ACCESS_TOKEN_KEY, tokens.access);
  writeKey(REFRESH_TOKEN_KEY, tokens.refresh);
}

export function clearAuthTokens(): void {
  removeKey(ACCESS_TOKEN_KEY);
  removeKey(REFRESH_TOKEN_KEY);
  authClearedListeners.forEach((listener) => listener());
}

export function onAuthCleared(listener: AuthClearedListener): () => void {
  authClearedListeners.add(listener);
  return () => {
    authClearedListeners.delete(listener);
  };
}