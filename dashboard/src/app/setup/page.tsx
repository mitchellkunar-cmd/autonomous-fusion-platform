"use client";

import { useState } from "react";
import { runSetup, pollJob } from "@/lib/api";
import { useFusionConnection } from "@/lib/fusion-connection";
import FusionConnectionBanner from "@/components/FusionConnectionBanner";

interface PlanStep {
  task_id: string;
  task_name: string;
  module: string;
  dependencies: string[];
  fsm_path: string;
  rest_payload?: Record<string, unknown>;
}

interface SetupPlan {
  plan_name: string;
  description: string;
  summary?: string;
  steps: PlanStep[];
  estimated_modules: string[];
}

export default function SetupPlannerPage() {
  const [instruction, setInstruction] = useState("");
  const [simple, setSimple] = useState(false);
  const [plan, setPlan] = useState<SetupPlan | null>(null);
  const [progress, setProgress] = useState<string[]>([]);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const [expandedStep, setExpandedStep] = useState<string | null>(null);
  const { url: fusionUrl, username: fusionUsername, password: fusionPassword, connected: fusionConnected } = useFusionConnection();

  const handleGenerate = async () => {
    if (!instruction.trim()) return;
    if (!fusionConnected) {
      setError("Connect to Fusion in the Workspace tab before generating a setup plan.");
      return;
    }
    setRunning(true);
    setError("");
    setProgress([]);
    setPlan(null);

    try {
      const { job_id } = await runSetup({
        instruction: instruction.trim(),
        simple,
        fusion_base_url: fusionUrl,
        fusion_username: fusionUsername,
        fusion_password: fusionPassword,
      });
      pollJob(job_id, {
        onProgress: (msg) => setProgress((p) => [...p, msg]),
        onComplete: (data) => {
          const d = data as Record<string, unknown>;
          setPlan(d.plan as SetupPlan);
          setRunning(false);
        },
        onError: (err) => { setError(err); setRunning(false); },
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
      setRunning(false);
    }
  };

  const exportPlan = () => {
    if (!plan) return;
    const blob = new Blob([JSON.stringify(plan, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "setup-plan.json";
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div>
      <div className="flex items-start justify-between mb-8">
        <div>
          <h1 className="font-heading text-xl font-bold text-text-primary">Setup Planner</h1>
          <p className="mt-1 text-sm text-text-muted">Generate Oracle Fusion setup plans from natural language</p>
        </div>
        {plan && (
          <div className="flex gap-2">
            <button className="btn-secondary text-xs" onClick={exportPlan}>Export JSON</button>
          </div>
        )}
      </div>

      <FusionConnectionBanner />

      {/* Input */}
      <div className="card max-w-3xl">
        <h3 className="font-heading text-sm font-semibold text-text-primary mb-4">
          Describe your setup requirements
        </h3>
        <textarea
          className="input w-full resize-none"
          rows={4}
          placeholder="e.g. Set up a new inventory organization for the Dallas plant..."
          value={instruction}
          onChange={(e) => setInstruction(e.target.value)}
        />
        <div className="mt-4 flex items-center justify-between border-t border-border pt-4">
          <label className="flex items-center gap-2 cursor-pointer">
            <input type="checkbox" className="accent-accent" checked={simple} onChange={(e) => setSimple(e.target.checked)} />
            <span className="text-sm text-text-muted">Deterministic mode <span className="text-xs text-text-faint">(no LLM)</span></span>
          </label>
          <button className="btn-primary" onClick={handleGenerate} disabled={running || !instruction.trim()}>
            {running ? "Generating..." : "Generate Plan"}
          </button>
        </div>
      </div>

      {/* Progress */}
      {running && progress.length > 0 && (
        <div className="card mt-4 max-w-3xl">
          <div className="flex items-center gap-2 mb-3">
            <div className="spinner" />
            <span className="text-sm font-medium text-text-secondary">Building setup plan...</span>
          </div>
          <div className="space-y-1 rounded-card bg-bg p-3 border border-border">
            {progress.map((p, i) => (
              <p key={i} className="text-xs text-text-muted">{p}</p>
            ))}
          </div>
        </div>
      )}

      {/* Error */}
      {error && (
        <div className="mt-4 max-w-3xl rounded-card border border-danger/20 bg-danger/5 p-4">
          <p className="text-sm font-semibold text-danger">Plan Generation Failed</p>
          <p className="mt-0.5 text-xs text-danger/80">{error}</p>
        </div>
      )}

      {/* Plan */}
      {plan && (
        <div className="mt-6">
          {/* Plan header */}
          <div className="card mb-4">
            <div className="flex items-start justify-between">
              <div>
                <h2 className="font-heading text-base font-semibold text-text-primary">
                  {plan.plan_name || "Setup Plan"}
                </h2>
                <p className="mt-0.5 text-xs text-text-faint">
                  {plan.steps?.length ?? 0} steps &middot; {plan.estimated_modules?.length ?? 0} modules
                </p>
                {plan.description && (
                  <p className="mt-2 text-sm text-text-muted">{plan.description}</p>
                )}
              </div>
              {plan.estimated_modules?.length > 0 && (
                <div className="flex gap-1.5">
                  {plan.estimated_modules.map((m) => (
                    <span key={m} className="rounded-btn bg-accent/10 px-2 py-0.5 text-xs font-medium text-accent">{m}</span>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* AI Summary */}
          {plan.summary && (
            <div className="mb-4 rounded-card border border-accent/20 bg-accent/5 p-4">
              <p className="text-[10px] font-semibold uppercase tracking-wider text-accent mb-1">AI Analysis</p>
              <p className="text-sm leading-relaxed text-text-secondary">{plan.summary}</p>
            </div>
          )}

          {/* Steps */}
          <div className="space-y-2">
            {plan.steps?.map((step, i) => {
              const open = expandedStep === step.task_id;
              return (
                <div
                  key={step.task_id}
                  className={`card cursor-pointer transition-colors ${open ? "border-accent/30" : ""}`}
                  onClick={() => setExpandedStep(open ? null : step.task_id)}
                >
                  <div className="flex items-start justify-between">
                    <div className="flex items-start gap-3">
                      <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-bg-elevated text-xs font-bold text-text-muted">
                        {i + 1}
                      </span>
                      <div>
                        <p className="text-sm font-medium text-text-primary">{step.task_name}</p>
                        <div className="mt-1 flex items-center gap-2">
                          <span className="text-[10px] text-text-faint font-mono">{step.task_id}</span>
                          <span className="text-[10px] text-accent font-medium">{step.module}</span>
                        </div>
                      </div>
                    </div>
                    <span className="text-xs text-text-faint">{open ? "\u25B2" : "\u25BC"}</span>
                  </div>

                  {step.dependencies?.length > 0 && (
                    <div className="mt-2 flex items-center gap-1.5">
                      <span className="text-[10px] text-text-faint">Requires:</span>
                      {step.dependencies.map((d) => (
                        <span key={d} className="rounded-btn bg-warning/10 px-1.5 py-0.5 text-[10px] font-medium text-warning">{d}</span>
                      ))}
                    </div>
                  )}

                  {open && (
                    <div className="mt-3 border-t border-border pt-3">
                      {step.fsm_path && (
                        <p className="text-xs text-text-muted mb-2">
                          FSM Path: <code className="font-mono text-text-secondary bg-bg px-1 py-0.5 rounded">{step.fsm_path}</code>
                        </p>
                      )}
                      {step.rest_payload && (
                        <div>
                          <p className="text-xs font-medium text-text-muted mb-1">REST Payload</p>
                          <pre className="max-h-48 overflow-auto rounded-card bg-bg p-3 font-mono text-xs text-text-muted border border-border">
                            {JSON.stringify(step.rest_payload, null, 2)}
                          </pre>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
