"use client";

export const ACCESS_TOKEN_KEY = "nexova_access_token";

const AUTH_API_URL = (
  process.env.NEXT_PUBLIC_NEXOVA_API_URL ?? "http://127.0.0.1:8000"
).replace(/\/$/, "");

export interface UserProfile {
  id: string;
  user_id: string;
  name: string;
  phone: string | null;
  address: string | null;
}

export interface AuthUser {
  email: string;
  role: string;
  profile: UserProfile | null;
}

export class AuthApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
    public readonly body: unknown,
  ) {
    super(message);
    this.name = "AuthApiError";
  }
}

export function getAccessToken(): string | null {
  if (typeof window === "undefined") return null;
  const token = window.localStorage.getItem(ACCESS_TOKEN_KEY);
  if (!token || !isTokenUnexpired(token)) {
    window.localStorage.removeItem(ACCESS_TOKEN_KEY);
    return null;
  }
  return token;
}

function isTokenUnexpired(token: string): boolean {
  try {
    const payloadPart = token.split(".")[1];
    if (!payloadPart) return false;
    const normalized = payloadPart.replace(/-/g, "+").replace(/_/g, "/");
    const payload: unknown = JSON.parse(window.atob(normalized));
    if (typeof payload !== "object" || payload === null || !("exp" in payload)) return false;
    return typeof payload.exp === "number" && payload.exp * 1000 > Date.now();
  } catch {
    return false;
  }
}

export function storeAccessToken(token: string): void {
  if (typeof window === "undefined" || !isTokenUnexpired(token)) {
    throw new Error("The server returned an invalid or expired sign-in token.");
  }
  window.localStorage.setItem(ACCESS_TOKEN_KEY, token);
}

export function clearAccessToken(): void {
  if (typeof window !== "undefined") {
    window.localStorage.removeItem(ACCESS_TOKEN_KEY);
  }
}

export function redirectToLogin(): void {
  if (typeof window === "undefined") return;
  clearAccessToken();
  const next = `${window.location.pathname}${window.location.search}`;
  const query = next && next !== "/login" ? `?next=${encodeURIComponent(next)}` : "";
  window.location.assign(new URL(`/login${query}`, window.location.origin).toString());
}

export async function authRequest<T>(
  path: string,
  options: RequestInit = {},
  requiresAuth = true,
): Promise<T> {
  const headers = new Headers(options.headers);
  if (options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  if (requiresAuth) {
    const token = getAccessToken();
    if (!token) {
      redirectToLogin();
      throw new AuthApiError("Please sign in to continue.", 401, null);
    }
    headers.set("Authorization", `Bearer ${token}`);
  }

  let response: Response;
  try {
    response = await fetch(`${AUTH_API_URL}${path}`, {
      ...options,
      headers,
      cache: "no-store",
    });
  } catch {
    throw new Error("Could not connect to the authentication service. Please try again.");
  }

  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const message = readErrorMessage(body, response.status);
    if (response.status === 401 && requiresAuth) redirectToLogin();
    throw new AuthApiError(message, response.status, body);
  }
  return body as T;
}

function readErrorMessage(body: unknown, status: number): string {
  if (typeof body === "object" && body !== null && "detail" in body) {
    const detail = body.detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) {
      return detail
        .map((item) =>
          typeof item === "object" && item !== null && "msg" in item && typeof item.msg === "string"
            ? item.msg
            : null,
        )
        .filter((message): message is string => message !== null)
        .join(" ");
    }
  }
  return status >= 500
    ? "The authentication service is having trouble. Please try again shortly."
    : `The request could not be completed (HTTP ${status}).`;
}

export function getFieldErrors(error: unknown): Record<string, string> {
  if (!(error instanceof AuthApiError)) return {};
  if (error.status === 409) return { email: "This email address is already registered." };
  if (typeof error.body !== "object" || error.body === null) return {};
  const detail = "detail" in error.body ? error.body.detail : null;
  if (!Array.isArray(detail)) return {};

  const fields: Record<string, string> = {};
  for (const item of detail) {
    if (typeof item !== "object" || item === null || !("loc" in item) || !("msg" in item)) continue;
    const location = item.loc;
    const message = item.msg;
    if (!Array.isArray(location) || typeof message !== "string") continue;
    const field = location.at(-1);
    if (typeof field === "string") fields[field] = message;
  }
  return fields;
}

export async function getCurrentUser(): Promise<AuthUser> {
  return authRequest<AuthUser>("/auth/me");
}

export async function login(email: string, password: string): Promise<string> {
  const form = new URLSearchParams({ username: email, password });
  const result = await authRequest<{ access_token: string }>(
    "/auth/login",
    {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: form.toString(),
    },
    false,
  );
  if (typeof result.access_token !== "string") throw new Error("The server did not return a sign-in token.");
  return result.access_token;
}

export async function register(input: {
  email: string;
  password: string;
  name: string;
  phone: string;
  address: string;
}): Promise<void> {
  await authRequest<unknown>(
    "/users",
    { method: "POST", body: JSON.stringify(input) },
    false,
  );
}

export async function updateMyProfile(input: {
  name: string;
  phone: string;
  address: string;
}): Promise<UserProfile> {
  return authRequest<UserProfile>("/profiles/me", {
    method: "PUT",
    body: JSON.stringify(input),
  });
}