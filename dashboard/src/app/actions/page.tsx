"use client";

import { useState } from "react";
import { proposeAction, executeAction, pollJob } from "@/lib/api";
import type { ActionPlan, ProposeActionResult, ExecuteActionResult } from "@/lib/api";
import { useFusionConnection } from "@/lib/fusion-connection";
import FusionConnectionBanner from "@/components/FusionConnectionBanner";

const EXAMPLES = [
  "Create a new supplier called Globex Inc as a US tax payer",
  "Update purchase order 12345's status to Cancelled",
  "Disable inventory organization with code OBSOLETE01",
  "Add a new location called DALLAS02 in Dallas, TX",
];

type Phase = "idle" | "proposing" | "review" | "executing" | "done";

export default function ActionsPage() {
  const [instruction, setInstruction] = useState("");
  const [phase, setPhase] = useState<Phase>("idle");
  const [progress, setProgress] = useState<string[]>([]);
  const [proposal, setProposal] = useState<ActionPlan | null>(null);
  const [commentary, setCommentary] = useState("");
  const [precheck, setPrecheck] = useState<string | null>(null);
  const [executeResult, setExecuteResult] = useState<ExecuteActionResult | null>(null);
  const [error, setError] = useState("");
  const { url: fusionUrl, username: fusionUsername, password: fusionPassword, connected: fusionConnected } = useFusionConnection();

  const handlePropose = async () => {
    if (!instruction.trim()) return;
    if (!fusionConnected) {
      setError("Connect to Fusion in the Workspace tab before proposing an action.");
      return;
    }
    setPhase("proposing");
    setError("");
    setProgress([]);
    setProposal(null);
    setCommentary("");
    setExecuteResult(null);

    try {
      const { job_id } = await proposeAction({
        instruction: instruction.trim(),
        fusion_base_url: fusionUrl,
        fusion_username: fusionUsername,
        fusion_password: fusionPassword,
      });
      pollJob(job_id, {
        onProgress: (msg) => setProgress((p) => [...p, msg]),
        onComplete: (data) => {
          const res = data as ProposeActionResult;
          setProposal(res.proposal);
          setCommentary(res.commentary || "");
          setPrecheck(res.precheck ?? null);
          setPhase(res.proposal ? "review" : "idle");
        },
        onError: (err) => {
          setError(err);
          setPhase("idle");
        },
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
      setPhase("idle");
    }
  };

  const handleConfirm = async () => {
    if (!proposal) return;
    setPhase("executing");
    setError("");
    setProgress([]);

    try {
      const { job_id } = await executeAction({
        plan: proposal,
        fusion_base_url: fusionUrl,
        fusion_username: fusionUsername,
        fusion_password: fusionPassword,
      });
      pollJob(job_id, {
        onProgress: (msg) => setProgress((p) => [...p, msg]),
        onComplete: (data) => {
          setExecuteResult(data as ExecuteActionResult);
          setPhase("done");
        },
        onError: (err) => {
          setError(err);
          setPhase("review");
        },
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
      setPhase("review");
    }
  };

  const handleCancel = () => {
    setProposal(null);
    setCommentary("");
    setPrecheck(null);
    setPhase("idle");
  };

  const reset = () => {
    setInstruction("");
    setProposal(null);
    setCommentary("");
    setPrecheck(null);
    setExecuteResult(null);
    setError("");
    setProgress([]);
    setPhase("idle");
  };

  const running = phase === "proposing" || phase === "executing";

  return (
    <div>
      <div className="mb-8">
        <h1 className="font-heading text-xl font-bold text-text-primary">Actions</h1>
        <p className="mt-1 text-sm text-text-muted">Execute REST API actions in Oracle Fusion &mdash; review every call before it runs</p>
      </div>

      <FusionConnectionBanner />

      {/* Prompt */}
      {(phase === "idle" || phase === "proposing") && (
        <div className="card max-w-3xl">
          <h3 className="font-heading text-sm font-semibold text-text-primary mb-4">
            What action do you want to take?
          </h3>
          <textarea
            className="input w-full resize-none"
            rows={4}
            placeholder="e.g. Create a new supplier called Globex Inc as a US tax payer"
            value={instruction}
            onChange={(e) => setInstruction(e.target.value)}
            disabled={running}
          />
          <div className="mt-3 flex flex-wrap gap-1.5">
            {EXAMPLES.map((ex) => (
              <button
                key={ex}
                type="button"
                onClick={() => setInstruction(ex)}
                disabled={running}
                className="rounded-btn border border-border bg-bg-card px-2.5 py-1 text-[11px] text-text-muted transition-colors hover:border-border-hover hover:text-text-secondary disabled:opacity-50"
              >
                {ex}
              </button>
            ))}
          </div>
          <div className="mt-4 flex items-center justify-end border-t border-border pt-4">
            <button
              className="btn-primary"
              onClick={handlePropose}
              disabled={running || !instruction.trim()}
            >
              {phase === "proposing" ? "Proposing..." : "Propose Action"}
            </button>
          </div>
        </div>
      )}

      {/* Progress */}
      {running && progress.length > 0 && (
        <div className="card mt-4 max-w-3xl">
          <div className="mb-3 flex items-center gap-2">
            <div className="spinner" />
            <span className="text-sm font-medium text-text-secondary">
              {phase === "proposing" ? "Planning..." : "Executing in Fusion..."}
            </span>
          </div>
          <div className="space-y-1 rounded-card border border-border bg-bg p-3">
            {progress.map((p, i) => (
              <p key={i} className="text-xs text-text-muted">{p}</p>
            ))}
          </div>
        </div>
      )}

      {/* Commentary fallback if no proposal */}
      {phase === "idle" && commentary && !proposal && (
        <div className="mt-4 max-w-3xl rounded-card border border-warning/20 bg-warning/5 p-4">
          <p className="text-xs font-semibold uppercase tracking-wider text-warning mb-1">Agent could not produce a proposal</p>
          <p className="whitespace-pre-wrap text-sm text-text-secondary">{commentary}</p>
        </div>
      )}

      {/* Review */}
      {phase === "review" && proposal && (
        <div className="mt-6 max-w-3xl">
          <div className={`card border-l-4 ${riskBorder(proposal.risk)}`}>
            <div className="mb-4 flex items-start justify-between">
              <div>
                <p className="text-[10px] font-semibold uppercase tracking-wider text-text-faint">Proposed Action</p>
                <h3 className="mt-1 font-heading text-base font-semibold text-text-primary">{proposal.summary}</h3>
              </div>
              <span className={`rounded-btn px-2 py-1 text-[10px] font-semibold uppercase tracking-wider ${riskBadge(proposal.risk)}`}>
                {proposal.risk} risk
              </span>
            </div>

            {precheck && (
              <div className="mb-4 flex items-center gap-2 rounded-card border border-success/20 bg-success/5 px-3 py-2">
                <div className="dot dot-ok" />
                <span className="text-xs text-text-secondary">{precheck}</span>
              </div>
            )}

            {commentary && (
              <p className="mb-4 text-sm text-text-secondary">{commentary}</p>
            )}

            <div className="space-y-3 rounded-card border border-border bg-bg p-4">
              <div>
                <p className="text-[10px] font-semibold uppercase tracking-wider text-text-faint">Method</p>
                <p className={`mt-0.5 font-mono text-sm font-bold ${methodColor(proposal.method)}`}>{proposal.method}</p>
              </div>
              <div>
                <p className="text-[10px] font-semibold uppercase tracking-wider text-text-faint">Resource Path</p>
                <p className="mt-0.5 break-all font-mono text-xs text-text-secondary">{proposal.resource_path}</p>
              </div>
              {proposal.query_params && Object.keys(proposal.query_params).length > 0 && (
                <div>
                  <p className="text-[10px] font-semibold uppercase tracking-wider text-text-faint">Query Params</p>
                  <pre className="mt-0.5 max-h-32 overflow-auto font-mono text-xs text-text-muted">
                    {JSON.stringify(proposal.query_params, null, 2)}
                  </pre>
                </div>
              )}
              {proposal.payload && (
                <div>
                  <p className="text-[10px] font-semibold uppercase tracking-wider text-text-faint">Request Body</p>
                  <pre className="mt-0.5 max-h-64 overflow-auto rounded border border-border bg-bg-card p-3 font-mono text-xs text-text-muted">
                    {JSON.stringify(proposal.payload, null, 2)}
                  </pre>
                </div>
              )}
            </div>

            <div className="mt-5 flex items-center justify-end gap-2 border-t border-border pt-4">
              <button className="btn-secondary text-xs" onClick={handleCancel}>Cancel</button>
              <button
                className={`text-xs ${proposal.risk === "high" ? "btn-danger" : "btn-primary"}`}
                onClick={handleConfirm}
              >
                Confirm &amp; Execute
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Result */}
      {phase === "done" && executeResult && (
        <div className="mt-6 max-w-3xl">
          <div className="card border-l-4 border-success">
            <div className="mb-4">
              <p className="text-[10px] font-semibold uppercase tracking-wider text-success">Action Executed</p>
              <h3 className="mt-1 font-heading text-base font-semibold text-text-primary">{executeResult.plan.summary}</h3>
              <p className="mt-2 font-mono text-xs text-text-faint">
                {executeResult.plan.method} {executeResult.plan.resource_path}
              </p>
            </div>
            <div>
              <p className="text-[10px] font-semibold uppercase tracking-wider text-text-faint">Fusion Response</p>
              <pre className="mt-1 max-h-80 overflow-auto rounded-card border border-border bg-bg p-3 font-mono text-xs text-text-muted">
                {JSON.stringify(executeResult.response, null, 2)}
              </pre>
            </div>
            <div className="mt-4 flex justify-end border-t border-border pt-4">
              <button className="btn-secondary text-xs" onClick={reset}>New Action</button>
            </div>
          </div>
        </div>
      )}

      {/* Error */}
      {error && (
        <div className="mt-4 max-w-3xl rounded-card border border-danger/20 bg-danger/5 p-4">
          <p className="text-sm font-semibold text-danger">Failed</p>
          <p className="mt-0.5 whitespace-pre-wrap text-xs text-danger/80">{error}</p>
        </div>
      )}
    </div>
  );
}

function methodColor(method: string): string {
  switch (method) {
    case "POST": return "text-success";
    case "PUT":
    case "PATCH": return "text-accent";
    case "DELETE": return "text-danger";
    default: return "text-text-secondary";
  }
}

function riskBorder(risk: string): string {
  switch (risk) {
    case "high": return "border-danger";
    case "medium": return "border-warning";
    default: return "border-success";
  }
}

function riskBadge(risk: string): string {
  switch (risk) {
    case "high": return "bg-danger/10 text-danger";
    case "medium": return "bg-warning/10 text-warning";
    default: return "bg-success/10 text-success";
  }
}
