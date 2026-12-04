/**
 * API client for the Secure AI Gateway (port 8080).
 * Handles audit logs, policies, usage stats, and health checks.
 *
 * Paths here are relative to the gateway root. The GATEWAY_URL prefix
 * (default "/api/gw") is prepended automatically, so use gateway-native
 * paths like "/health", "/v1/audit", etc.
 */

const GATEWAY_URL =
  process.env.NEXT_PUBLIC_GATEWAY_URL ?? "/api/gw";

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
  version?: string;
  uptime?: string;
}

export interface UsageStats {
  totalRequests: number;
  maskedItems: number;
  policyBlocks: number;
  activeSessions: number;
}

export interface AuditLogEntry {
  request_id: string;
  timestamp: string;
  sanitized_prompt: string;
  user_identifier: string;
  status_code: number;
  tokens_input: number;
  tokens_output: number;
  masking_actions: unknown[] | null;
  policy_result: string;
}

export interface AuditLogsResponse {
  data: AuditLogEntry[];
  page: number;
  per_page: number;
  total: number;
  total_pages: number;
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
  // The gateway doesn't have a dedicated stats endpoint yet.
  // Derive basic stats from the audit log.
  return getAuditLogs({ per_page: 1 }).then((r) => ({
    totalRequests: r.total,
    maskedItems: 0,
    policyBlocks: 0,
    activeSessions: 0,
  }));
}

export function getAuditLogs(params?: {
  page?: number;
  per_page?: number;
}): Promise<AuditLogsResponse> {
  const qs = new URLSearchParams();
  if (params?.page) qs.set("page", String(params.page));
  if (params?.per_page) qs.set("per_page", String(params.per_page));
  const suffix = qs.toString() ? `?${qs}` : "";
  return request<AuditLogsResponse>(`/v1/audit${suffix}`);
}

export function getPolicies(): Promise<Policy[]> {
  return request<Policy[]>("/v1/policies");
}

export function getPolicy(id: string): Promise<Policy> {
  return request<Policy>(`/v1/policies/${id}`);
}

export function createPolicy(
  body: Omit<Policy, "id" | "createdAt" | "updatedAt">
): Promise<Policy> {
  return request<Policy>("/v1/policies", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export function updatePolicy(
  id: string,
  body: Partial<Policy>
): Promise<Policy> {
  return request<Policy>(`/v1/policies/${id}`, {
    method: "PUT",
    body: JSON.stringify(body),
  });
}

export function deletePolicy(id: string): Promise<void> {
  return request<void>(`/v1/policies/${id}`, { method: "DELETE" });
}
