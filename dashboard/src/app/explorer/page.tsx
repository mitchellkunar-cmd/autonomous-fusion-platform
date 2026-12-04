"use client";

import { useEffect, useState } from "react";
import { runQuery, pollJob, getQueryExcelUrl, getJobStatus } from "@/lib/api";
import type { QueryResult } from "@/lib/api";
import { useFusionConnection } from "@/lib/fusion-connection";
import FusionConnectionBanner from "@/components/FusionConnectionBanner";

const STORAGE_KEY = "afp.explorer.lastQuery.v1";

interface StoredQuery {
  jobId: string;
  instruction: string;
  maxRows: number;
}

const PREVIEW_LIMIT = 50;

const EXAMPLES = [
  "Pull all active inventory organizations in the US1 Business Unit",
  "Show me all open purchase orders from supplier ACME Corp",
  "List unpaid AP invoices due in the next 30 days",
  "Get all suppliers with status ACTIVE in the US",
];

export default function DataExplorerPage() {
  const [instruction, setInstruction] = useState("");
  const [maxRows, setMaxRows] = useState(500);
  const [running, setRunning] = useState(false);
  const [progress, setProgress] = useState<string[]>([]);
  const [result, setResult] = useState<QueryResult | null>(null);
  const [jobId, setJobId] = useState<string | null>(null);
  const [error, setError] = useState("");
  const { url: fusionUrl, username: fusionUsername, password: fusionPassword, connected: fusionConnected } = useFusionConnection();

  // Rehydrate the last query result on mount so navigating away and back doesn't
  // wipe the table. The job result lives server-side in Redis; we just need to
  // remember the jobId.
  useEffect(() => {
    try {
      const raw = sessionStorage.getItem(STORAGE_KEY);
      if (!raw) return;
      const stored = JSON.parse(raw) as StoredQuery;
      if (!stored.jobId) return;
      setInstruction(stored.instruction || "");
      setMaxRows(stored.maxRows || 500);
      setJobId(stored.jobId);
      getJobStatus(stored.jobId)
        .then((job) => {
          if (job.status === "completed" && job.result) {
            setResult(job.result as unknown as QueryResult);
          } else if (job.status === "failed") {
            setError(job.error || "Previous query failed");
          }
        })
        .catch(() => {
          // Stored jobId no longer valid (e.g. server restarted) — clear it.
          sessionStorage.removeItem(STORAGE_KEY);
        });
    } catch {
      sessionStorage.removeItem(STORAGE_KEY);
    }
  }, []);

  const handleRun = async () => {
    if (!instruction.trim()) return;
    if (!fusionConnected) {
      setError("Connect to Fusion in the Workspace tab before running a query.");
      return;
    }
    setRunning(true);
    setError("");
    setProgress([]);
    setResult(null);
    setJobId(null);

    try {
      const { job_id } = await runQuery({
        instruction: instruction.trim(),
        max_rows: maxRows,
        fusion_base_url: fusionUrl,
        fusion_username: fusionUsername,
        fusion_password: fusionPassword,
      });
      setJobId(job_id);
      pollJob(job_id, {
        onProgress: (msg) => setProgress((p) => [...p, msg]),
        onComplete: (data) => {
          setResult(data as QueryResult);
          setRunning(false);
          try {
            const stored: StoredQuery = { jobId: job_id, instruction: instruction.trim(), maxRows };
            sessionStorage.setItem(STORAGE_KEY, JSON.stringify(stored));
          } catch {
            // sessionStorage unavailable (private mode / quota) — fail silently
          }
        },
        onError: (err) => {
          setError(err);
          setRunning(false);
        },
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
      setRunning(false);
    }
  };

  const previewRows = result ? result.rows.slice(0, PREVIEW_LIMIT) : [];
  const truncated = result ? result.rows.length > PREVIEW_LIMIT : false;

  return (
    <div>
      <div className="mb-8">
        <h1 className="font-heading text-xl font-bold text-text-primary">Data Explorer</h1>
        <p className="mt-1 text-sm text-text-muted">Pull any data from Oracle Fusion and export to Excel</p>
      </div>

      <FusionConnectionBanner />

      {/* Prompt input */}
      <div className="card max-w-3xl">
        <h3 className="font-heading text-sm font-semibold text-text-primary mb-4">
          What data do you want to pull?
        </h3>
        <textarea
          className="input w-full resize-none"
          rows={4}
          placeholder="e.g. Pull all active inventory organizations in the US1 Business Unit"
          value={instruction}
          onChange={(e) => setInstruction(e.target.value)}
        />
        <div className="mt-3 flex flex-wrap gap-1.5">
          {EXAMPLES.map((ex) => (
            <button
              key={ex}
              type="button"
              onClick={() => setInstruction(ex)}
              className="rounded-btn border border-border bg-bg-card px-2.5 py-1 text-[11px] text-text-muted transition-colors hover:border-border-hover hover:text-text-secondary"
            >
              {ex}
            </button>
          ))}
        </div>
        <div className="mt-4 flex items-center justify-between border-t border-border pt-4">
          <div className="flex items-center gap-3">
            <label className="text-xs font-medium text-text-muted">Max rows</label>
            <input
              type="number"
              className="input w-24 py-1.5 text-xs"
              min={1}
              max={10000}
              value={maxRows}
              onChange={(e) => setMaxRows(Math.max(1, Math.min(10000, Number(e.target.value) || 500)))}
            />
          </div>
          <button className="btn-primary" onClick={handleRun} disabled={running || !instruction.trim()}>
            {running ? "Running..." : "Run Query"}
          </button>
        </div>
      </div>

      {/* Progress */}
      {running && progress.length > 0 && (
        <div className="card mt-4 max-w-3xl">
          <div className="mb-3 flex items-center gap-2">
            <div className="spinner" />
            <span className="text-sm font-medium text-text-secondary">Querying Fusion...</span>
          </div>
          <div className="space-y-1 rounded-card border border-border bg-bg p-3">
            {progress.map((p, i) => (
              <p key={i} className="text-xs text-text-muted">{p}</p>
            ))}
          </div>
        </div>
      )}

      {/* Error */}
      {error && (
        <div className="mt-4 max-w-3xl rounded-card border border-danger/20 bg-danger/5 p-4">
          <p className="text-sm font-semibold text-danger">Query Failed</p>
          <p className="mt-0.5 whitespace-pre-wrap text-xs text-danger/80">{error}</p>
        </div>
      )}

      {/* Result */}
      {result && (
        <div className="mt-6">
          <div className="card mb-4">
            <div className="flex items-start justify-between gap-4">
              <div className="flex-1">
                <h2 className="font-heading text-base font-semibold text-text-primary">
                  {result.row_count.toLocaleString()} row{result.row_count === 1 ? "" : "s"} returned
                </h2>
                {result.summary && (
                  <p className="mt-2 text-sm leading-relaxed text-text-secondary">{result.summary}</p>
                )}
                {result.tool_calls.length > 0 && (
                  <div className="mt-3 space-y-1">
                    {result.tool_calls.map((t, i) => (
                      <p key={i} className="font-mono text-[11px] text-text-faint">
                        GET {t.path} &middot; returned {t.returned}{t.has_more ? " (more available)" : ""}
                      </p>
                    ))}
                  </div>
                )}
              </div>
              {jobId && result.row_count > 0 && (
                <a
                  className="btn-primary text-xs"
                  href={getQueryExcelUrl(jobId)}
                  download
                >
                  Download Excel
                </a>
              )}
            </div>
          </div>

          {/* Preview table */}
          {result.row_count > 0 ? (
            <div className="rounded-card border border-border overflow-hidden">
              {truncated && (
                <div className="border-b border-border bg-warning/5 px-4 py-2 text-xs text-warning">
                  Showing first {PREVIEW_LIMIT} rows of {result.row_count.toLocaleString()}. Download the Excel for the full dataset.
                </div>
              )}
              <div className="overflow-x-auto">
                <table className="min-w-full text-sm">
                  <thead className="bg-bg-elevated">
                    <tr>
                      {result.columns.map((col) => (
                        <th
                          key={col}
                          className="whitespace-nowrap border-b border-border px-3 py-2 text-left text-[11px] font-semibold uppercase tracking-wider text-text-faint"
                        >
                          {col}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {previewRows.map((row, ri) => (
                      <tr key={ri} className="border-b border-border last:border-b-0 hover:bg-bg-elevated/40">
                        {result.columns.map((col) => (
                          <td key={col} className="whitespace-nowrap px-3 py-1.5 font-mono text-xs text-text-secondary">
                            {formatCell(row[col])}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          ) : (
            <div className="card text-center py-8">
              <p className="text-sm text-text-muted">Query returned no rows.</p>
              <p className="mt-1 text-xs text-text-faint">Try loosening the filter or check the AI summary above.</p>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function formatCell(value: unknown): string {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "boolean") return value ? "true" : "false";
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}
