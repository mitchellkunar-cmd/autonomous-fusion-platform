/**
 * API client for the FastAPI Agent Service (port 8000).
 * Handles agent jobs, WebSocket streaming, and knowledge base operations.
 */

const AGENT_URL =
  process.env.NEXT_PUBLIC_AGENT_URL ?? "/api/agent";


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

/** Per-request Fusion credentials — included in requests to agents that call Fusion REST APIs. */
export interface FusionCredentials {
  fusion_base_url?: string;
  fusion_username?: string;
  fusion_password?: string;
  fusion_auth_token?: string;
}

export interface FbdiRequest extends FusionCredentials {
  instruction: string;
  output_format?: "json" | "csv";
}

export interface SetupRequest extends FusionCredentials {
  instruction: string;
  simple?: boolean;
}

export interface TestRequest extends FusionCredentials {
  plan_json?: Record<string, unknown>;
  fbdi_file?: Record<string, unknown>;
  connection?: Record<string, unknown>;
  suite_id?: string;
}

export interface ChatRequest {
  instruction: string;
}

export interface QueryRequest extends FusionCredentials {
  instruction: string;
  max_rows?: number;
}

export interface QueryResult {
  summary: string;
  columns: string[];
  rows: Record<string, unknown>[];
  row_count: number;
  tool_calls: Array<{ path: string; params: Record<string, string>; returned: number; has_more: boolean }>;
}

export interface ActionPlan {
  method: "POST" | "PUT" | "PATCH" | "DELETE";
  resource_path: string;
  payload?: Record<string, unknown> | null;
  query_params?: Record<string, string> | null;
  summary: string;
  risk: "low" | "medium" | "high";
}

export interface ProposeActionRequest extends FusionCredentials {
  instruction: string;
}

export interface ProposeActionResult {
  proposal: ActionPlan | null;
  commentary: string;
  precheck?: string | null;
}

export interface ExecuteActionRequest extends FusionCredentials {
  plan: ActionPlan;
}

export interface ExecuteActionResult {
  plan: ActionPlan;
  response: unknown;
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

export function runChat(body: ChatRequest): Promise<{ job_id: string; status: string }> {
  return request("/v1/agents/chat", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export function runQuery(body: QueryRequest): Promise<{ job_id: string; status: string }> {
  return request("/v1/agents/query", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

/** Returns the URL the browser should hit to download the Excel workbook for a completed query job. */
export function getQueryExcelUrl(jobId: string): string {
  return `${AGENT_URL}/v1/agents/query/${jobId}/excel.xlsx`;
}

export function proposeAction(body: ProposeActionRequest): Promise<{ job_id: string; status: string }> {
  return request("/v1/agents/action/propose", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export function executeAction(body: ExecuteActionRequest): Promise<{ job_id: string; status: string }> {
  return request("/v1/agents/action/execute", {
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
// Job polling (replaces WebSocket streaming for proxy compatibility)
// ---------------------------------------------------------------------------

export function pollJob(
  jobId: string,
  callbacks: {
    onProgress?: (message: string) => void;
    onComplete?: (data: unknown) => void;
    onError?: (error: string) => void;
  }
): { stop: () => void } {
  let stopped = false;
  let prevProgressLen = 0;

  const poll = async () => {
    while (!stopped) {
      try {
        const job = await getJobStatus(jobId);

        // Emit new progress messages
        if (job.progress && job.progress.length > prevProgressLen) {
          for (let i = prevProgressLen; i < job.progress.length; i++) {
            callbacks.onProgress?.(job.progress[i]);
          }
          prevProgressLen = job.progress.length;
        }

        if (job.status === "completed") {
          callbacks.onComplete?.(job.result);
          return;
        }
        if (job.status === "failed") {
          callbacks.onError?.(job.error || "Job failed");
          return;
        }
      } catch (err) {
        callbacks.onError?.(err instanceof Error ? err.message : String(err));
        return;
      }

      // Wait 2 seconds before next poll
      await new Promise((r) => setTimeout(r, 2000));
    }
  };

  poll();
  return { stop: () => { stopped = true; } };
}
