/**
 * API client for the Secure AI Gateway (port 8080).
 * Handles audit logs, policies, usage stats, and health checks.
 */

const GATEWAY_URL =
  process.env.NEXT_PUBLIC_GATEWAY_URL ?? "http://localhost:8080";

async function request<T>(
  path: string,
  init?: RequestInit
): Promise<T> {
  const res = await fetch(`${GATEWAY_URL}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    throw new Error(`Gateway ${res.status}: ${res.statusText}`);
  }
  return res.json() as Promise<T>;
}

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

export interface HealthResponse {
  status: string;
  version: string;
  uptime: string;
}

export interface UsageStats {
  totalRequests: number;
  maskedItems: number;
  policyBlocks: number;
  activeSessions: number;
}

export interface AuditLogEntry {
  id: string;
  timestamp: string;
  action: string;
  user: string;
  resource: string;
  status: string;
  details: Record<string, unknown>;
}

export interface AuditLogsResponse {
  entries: AuditLogEntry[];
  total: number;
  page: number;
  pageSize: number;
}

export interface Policy {
  id: string;
  name: string;
  description: string;
  enabled: boolean;
  rego: string;
  rules: Record<string, unknown>[];
  createdAt: string;
  updatedAt: string;
}

// ---------------------------------------------------------------------------
// API functions
// ---------------------------------------------------------------------------

export function getHealth(): Promise<HealthResponse> {
  return request<HealthResponse>("/health");
}

export function getUsageStats(): Promise<UsageStats> {
  return request<UsageStats>("/api/v1/stats/usage");
}

export function getAuditLogs(params?: {
  page?: number;
  pageSize?: number;
  user?: string;
  action?: string;
  status?: string;
  from?: string;
  to?: string;
}): Promise<AuditLogsResponse> {
  const qs = new URLSearchParams();
  if (params?.page) qs.set("page", String(params.page));
  if (params?.pageSize) qs.set("pageSize", String(params.pageSize));
  if (params?.user) qs.set("user", params.user);
  if (params?.action) qs.set("action", params.action);
  if (params?.status) qs.set("status", params.status);
  if (params?.from) qs.set("from", params.from);
  if (params?.to) qs.set("to", params.to);
  const suffix = qs.toString() ? `?${qs}` : "";
  return request<AuditLogsResponse>(`/api/v1/audit/logs${suffix}`);
}

export function getPolicies(): Promise<Policy[]> {
  return request<Policy[]>("/api/v1/policies");
}

export function getPolicy(id: string): Promise<Policy> {
  return request<Policy>(`/api/v1/policies/${id}`);
}

export function createPolicy(
  body: Omit<Policy, "id" | "createdAt" | "updatedAt">
): Promise<Policy> {
  return request<Policy>("/api/v1/policies", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export function updatePolicy(
  id: string,
  body: Partial<Policy>
): Promise<Policy> {
  return request<Policy>(`/api/v1/policies/${id}`, {
    method: "PUT",
    body: JSON.stringify(body),
  });
}

export function deletePolicy(id: string): Promise<void> {
  return request<void>(`/api/v1/policies/${id}`, { method: "DELETE" });
}
