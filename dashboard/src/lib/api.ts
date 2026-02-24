const GATEWAY_URL =
  process.env.NEXT_PUBLIC_GATEWAY_URL ?? "http://localhost:8080";

export interface HealthResponse {
  status: string;
  version: string;
  uptime: string;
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

export interface Policy {
  id: string;
  name: string;
  description: string;
  enabled: boolean;
  rules: Record<string, unknown>[];
  createdAt: string;
  updatedAt: string;
}

export interface UsageStats {
  totalRequests: number;
  maskedItems: number;
  policyBlocks: number;
  activeSessions: number;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${GATEWAY_URL}${path}`, {
    headers: {
      "Content-Type": "application/json",
    },
    ...init,
  });

  if (!res.ok) {
    throw new Error(`Gateway request failed: ${res.status} ${res.statusText}`);
  }

  return res.json() as Promise<T>;
}

export async function getHealth(): Promise<HealthResponse> {
  return request<HealthResponse>("/health");
}

export async function getAuditLogs(): Promise<AuditLogEntry[]> {
  return request<AuditLogEntry[]>("/api/v1/audit/logs");
}

export async function getPolicies(): Promise<Policy[]> {
  return request<Policy[]>("/api/v1/policies");
}

export async function getUsageStats(): Promise<UsageStats> {
  return request<UsageStats>("/api/v1/stats/usage");
}
