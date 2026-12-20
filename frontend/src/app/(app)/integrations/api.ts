// The Integrations page's calls to the query API (OMNI-1504, D-73): scoped keys and the agents' call log.
// Kept in this folder (slice 15 writes only here); it signs in the same way as `@/lib/api-client`.

import { ApiError, clearToken, getToken, setToken } from "@/lib/api-client";

export type Scope = "search" | "analyze" | "alerts:read" | "alerts:stream";
export type Role = "operator" | "analyst" | "admin";

export interface ApiKey {
  id: number;
  name: string;
  user_id: number;
  user_email: string;
  user_role: Role;
  scopes: Scope[];
  created_at: string;
  last_used_at: string | null;
  revoked_at: string | null;
}

export interface CreatedKey {
  id: number;
  name: string;
  // The only time the key is ever shown.
  key: string;
  scopes: Scope[];
  user_id: number;
}

export interface RequestLogRow {
  id: number;
  key_id: number | null;
  key_name: string | null;
  tool: string;
  args_summary: string | null;
  latency_ms: number;
  status: number;
  at: string;
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers = new Headers(options.headers);
  headers.set("Content-Type", "application/json");
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const response = await fetch(`/api${path}`, { ...options, headers });
  const renewed = response.headers.get("X-Access-Token");
  if (renewed) setToken(renewed);
  const data = await response.json().catch(() => null);
  if (response.status === 401 && token) {
    // The session died: back to sign-in, as everywhere else.
    clearToken();
    window.location.href = "/sign-in";
  }
  if (!response.ok) {
    const detail = data?.detail;
    throw new ApiError(response.status, typeof detail === "string" ? detail : "request failed");
  }
  return data as T;
}

export function listKeys(): Promise<ApiKey[]> {
  return request<ApiKey[]>("/integrations/keys");
}

export function createKey(name: string, scopes: Scope[]): Promise<CreatedKey> {
  return request<CreatedKey>("/integrations/keys", { method: "POST", body: JSON.stringify({ name, scopes }) });
}

export function revokeKey(id: number): Promise<ApiKey> {
  return request<ApiKey>(`/integrations/keys/${id}`, { method: "DELETE" });
}

export function listLog(keyId: number | null, limit = 100): Promise<RequestLogRow[]> {
  const params = new URLSearchParams({ limit: String(limit) });
  if (keyId !== null) params.set("key_id", String(keyId));
  return request<RequestLogRow[]>(`/integrations/log?${params}`);
}
