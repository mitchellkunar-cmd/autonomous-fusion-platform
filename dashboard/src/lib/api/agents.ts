/**
 * API client for the FastAPI Agent Service (port 8000).
 * Handles agent jobs, WebSocket streaming, and knowledge base operations.
 */

const AGENT_URL =
  process.env.NEXT_PUBLIC_AGENT_URL ?? "http://localhost:8000";

const AGENT_WS_URL =
  process.env.NEXT_PUBLIC_AGENT_WS_URL ?? "ws://localhost:8000";

async function request<T>(
  path: string,
  init?: RequestInit
): Promise<T> {
  const res = await fetch(`${AGENT_URL}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    const text = await res.text().catch(() => "");
    throw new Error(`Agent API ${res.status}: ${text || res.statusText}`);
  }
  return res.json() as Promise<T>;
}

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

export interface AgentJob {
  id: string;
  status: "pending" | "running" | "completed" | "failed";
  agent_type: string;
  result: Record<string, unknown> | null;
  error: string | null;
  progress: string[];
  created_at: string;
  updated_at: string;
}

export interface AgentHealthResponse {
  status: string;
  agents: string[];
  gateway_url: string;
}

export interface FbdiRequest {
  instruction: string;
  output_format?: "json" | "csv";
}

export interface SetupRequest {
  instruction: string;
  simple?: boolean;
}

export interface TestRequest {
  plan_json?: Record<string, unknown>;
  fbdi_file?: Record<string, unknown>;
  connection?: Record<string, unknown>;
  suite_id?: string;
}

export interface StreamMessage {
  type: "progress" | "complete" | "error";
  data: unknown;
}

// ---------------------------------------------------------------------------
// REST endpoints
// ---------------------------------------------------------------------------

export function getAgentHealth(): Promise<AgentHealthResponse> {
  return request<AgentHealthResponse>("/health");
}

export function runFbdi(body: FbdiRequest): Promise<{ job_id: string; status: string }> {
  return request("/v1/agents/fbdi", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export function runSetup(body: SetupRequest): Promise<{ job_id: string; status: string }> {
  return request("/v1/agents/setup", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export function runTest(body: TestRequest): Promise<{ job_id: string; status: string }> {
  return request("/v1/agents/test", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export function getJobStatus(jobId: string): Promise<AgentJob> {
  return request<AgentJob>(`/v1/agents/status/${jobId}`);
}

export function listJobs(limit?: number): Promise<AgentJob[]> {
  const qs = limit ? `?limit=${limit}` : "";
  return request<AgentJob[]>(`/v1/agents/jobs${qs}`);
}

// ---------------------------------------------------------------------------
// WebSocket streaming
// ---------------------------------------------------------------------------

export function streamJob(
  jobId: string,
  callbacks: {
    onProgress?: (message: string) => void;
    onComplete?: (data: unknown) => void;
    onError?: (error: string) => void;
  }
): WebSocket {
  const ws = new WebSocket(`${AGENT_WS_URL}/v1/agents/stream/${jobId}`);

  ws.onmessage = (event) => {
    const msg: StreamMessage = JSON.parse(event.data);
    switch (msg.type) {
      case "progress":
        callbacks.onProgress?.(msg.data as string);
        break;
      case "complete":
        callbacks.onComplete?.(msg.data);
        break;
      case "error":
        callbacks.onError?.(msg.data as string);
        break;
    }
  };

  ws.onerror = () => {
    callbacks.onError?.("WebSocket connection failed");
  };

  return ws;
}
