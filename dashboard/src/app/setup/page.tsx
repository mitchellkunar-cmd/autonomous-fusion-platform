"use client";

import { useState } from "react";
import { runSetup, streamJob } from "@/lib/api";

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
  steps: PlanStep[];
  estimated_modules: string[];
  validation?: Record<string, unknown>;
}

export default function SetupPlannerPage() {
  const [instruction, setInstruction] = useState("");
  const [simple, setSimple] = useState(false);
  const [plan, setPlan] = useState<SetupPlan | null>(null);
  const [progress, setProgress] = useState<string[]>([]);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const [selectedStep, setSelectedStep] = useState<string | null>(null);

  const handleGenerate = async () => {
    if (!instruction.trim()) return;
    setRunning(true);
    setError("");
    setProgress([]);
    setPlan(null);

    try {
      const { job_id } = await runSetup({
        instruction: instruction.trim(),
        simple,
      });

      streamJob(job_id, {
        onProgress: (msg) => setProgress((p) => [...p, msg]),
        onComplete: (data) => {
          const d = data as Record<string, unknown>;
          setPlan(d.plan as SetupPlan);
          setRunning(false);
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

  return (
    <div>
      <h1 className="text-2xl font-bold text-white">Setup Planner</h1>
      <p className="mt-1 text-sm text-gray-400">
        Generate Oracle Fusion setup plans from natural language
      </p>

      {/* Input */}
      <div className="card mt-6 max-w-2xl">
        <textarea
          className="input w-full"
          rows={3}
          placeholder="e.g. Set up a new inventory organization for the Dallas plant with 2 subinventories..."
          value={instruction}
          onChange={(e) => setInstruction(e.target.value)}
        />
        <div className="mt-4 flex items-center justify-between">
          <label className="flex items-center gap-2 text-sm text-gray-400">
            <input
              type="checkbox"
              className="rounded border-gray-700 bg-gray-800"
              checked={simple}
              onChange={(e) => setSimple(e.target.checked)}
            />
            Deterministic mode (no LLM)
          </label>
          <button
            className="btn-primary"
            onClick={handleGenerate}
            disabled={running || !instruction.trim()}
          >
            {running ? "Generating..." : "Generate Plan"}
          </button>
        </div>
      </div>

      {/* Progress */}
      {running && progress.length > 0 && (
        <div className="mt-4 border-l-2 border-indigo-600 pl-4">
          {progress.map((p, i) => (
            <p key={i} className="text-xs text-gray-500">
              {p}
            </p>
          ))}
          <div className="mt-1 flex items-center gap-2">
            <div className="h-1.5 w-1.5 animate-pulse rounded-full bg-indigo-500" />
            <span className="text-xs text-indigo-400">Working...</span>
          </div>
        </div>
      )}

      {/* Error */}
      {error && (
        <div className="mt-4 rounded-md border border-red-800 bg-red-900/20 p-4">
          <p className="text-sm text-red-400">{error}</p>
        </div>
      )}

      {/* Plan Visualization */}
      {plan && (
        <div className="mt-6">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-semibold text-white">
              {plan.plan_name || "Setup Plan"}
            </h2>
            <div className="flex gap-2">
              {plan.estimated_modules?.map((m) => (
                <span key={m} className="badge-blue">
                  {m}
                </span>
              ))}
            </div>
          </div>
          {plan.description && (
            <p className="mt-1 text-sm text-gray-400">{plan.description}</p>
          )}

          {/* Dependency Tree */}
          <div className="mt-4 grid grid-cols-1 gap-3 lg:grid-cols-2">
            {plan.steps?.map((step, i) => (
              <div
                key={step.task_id}
                className={`cursor-pointer rounded-lg border p-4 transition-colors ${
                  selectedStep === step.task_id
                    ? "border-indigo-600 bg-gray-900"
                    : "border-gray-800 bg-gray-900 hover:border-gray-700"
                }`}
                onClick={() =>
                  setSelectedStep(
                    selectedStep === step.task_id ? null : step.task_id
                  )
                }
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    <span className="flex h-6 w-6 items-center justify-center rounded bg-gray-800 text-xs font-bold text-gray-400">
                      {i + 1}
                    </span>
                    <span className="text-sm font-medium text-white">
                      {step.task_name}
                    </span>
                  </div>
                  <span className="badge-gray">{step.task_id}</span>
                </div>

                {step.dependencies?.length > 0 && (
                  <div className="mt-2 flex gap-1">
                    <span className="text-xs text-gray-500">Depends on:</span>
                    {step.dependencies.map((d) => (
                      <span key={d} className="badge-yellow text-[10px]">
                        {d}
                      </span>
                    ))}
                  </div>
                )}

                {selectedStep === step.task_id && (
                  <div className="mt-3 border-t border-gray-800 pt-3">
                    <p className="text-xs text-gray-500">
                      Module: {step.module}
                    </p>
                    {step.fsm_path && (
                      <p className="mt-1 text-xs text-gray-500">
                        FSM: {step.fsm_path}
                      </p>
                    )}
                    {step.rest_payload && (
                      <pre className="mt-2 max-h-40 overflow-auto rounded bg-gray-800 p-2 text-xs text-gray-400">
                        {JSON.stringify(step.rest_payload, null, 2)}
                      </pre>
                    )}
                  </div>
                )}
              </div>
            ))}
          </div>

          {/* Actions */}
          <div className="mt-6 flex gap-3">
            <button
              className="btn-primary text-xs"
              onClick={() => {
                const blob = new Blob(
                  [JSON.stringify(plan, null, 2)],
                  { type: "application/json" }
                );
                const url = URL.createObjectURL(blob);
                const a = document.createElement("a");
                a.href = url;
                a.download = "setup-plan.json";
                a.click();
                URL.revokeObjectURL(url);
              }}
            >
              Export Plan JSON
            </button>
            <button className="btn-secondary text-xs">
              Run Validation Tests
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
