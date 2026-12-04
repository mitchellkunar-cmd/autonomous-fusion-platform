"use client";

import { useState } from "react";
import { runFbdi, pollJob } from "@/lib/api";
import { useFusionConnection } from "@/lib/fusion-connection";
import FusionConnectionBanner from "@/components/FusionConnectionBanner";

type Step = "describe" | "review" | "validate" | "complete";

interface FileDefinition {
  template_id: string;
  sheets: Array<{
    name: string;
    columns: Array<{ name: string; data_type: string; required: boolean }>;
  }>;
  warnings: string[];
}

const STEPS: { key: Step; label: string }[] = [
  { key: "describe", label: "Describe" },
  { key: "review", label: "Generate" },
  { key: "validate", label: "Review" },
  { key: "complete", label: "Export" },
];

const STEP_ORDER: Step[] = ["describe", "review", "validate", "complete"];

function StepBar({ current }: { current: Step }) {
  const idx = STEP_ORDER.indexOf(current);
  return (
    <div className="flex items-center gap-1">
      {STEPS.map((s, i) => (
        <div key={s.key} className="flex items-center">
          <div
            className={`flex h-6 w-6 items-center justify-center rounded-full text-xs font-bold ${
              i < idx
                ? "bg-success/20 text-success"
                : i === idx
                  ? "bg-accent text-white"
                  : "bg-bg-elevated text-text-faint"
            }`}
          >
            {i < idx ? "\u2713" : i + 1}
          </div>
          <span
            className={`ml-1.5 text-xs font-medium ${
              i === idx ? "text-text-primary" : "text-text-faint"
            }`}
          >
            {s.label}
          </span>
          {i < STEPS.length - 1 && (
            <div className={`mx-3 h-px w-8 ${i < idx ? "bg-success" : "bg-border"}`} />
          )}
        </div>
      ))}
    </div>
  );
}

export default function FbdiStudioPage() {
  const [step, setStep] = useState<Step>("describe");
  const [instruction, setInstruction] = useState("");
  const [outputFormat, setOutputFormat] = useState<"json" | "csv">("json");
  const [progress, setProgress] = useState<string[]>([]);
  const [result, setResult] = useState<FileDefinition | null>(null);
  const [error, setError] = useState("");
  const [running, setRunning] = useState(false);
  const { url: fusionUrl, username: fusionUsername, password: fusionPassword, connected: fusionConnected } = useFusionConnection();

  const handleGenerate = async () => {
    if (!instruction.trim()) return;
    if (!fusionConnected) {
      setError("Connect to Fusion in the Workspace tab before generating an FBDI definition.");
      return;
    }
    setRunning(true);
    setError("");
    setProgress([]);
    setStep("review");

    try {
      const { job_id } = await runFbdi({
        instruction: instruction.trim(),
        output_format: outputFormat,
        fusion_base_url: fusionUrl,
        fusion_username: fusionUsername,
        fusion_password: fusionPassword,
      });
      pollJob(job_id, {
        onProgress: (msg) => setProgress((p) => [...p, msg]),
        onComplete: (data) => {
          const d = data as Record<string, unknown>;
          setResult(d.file_definition as FileDefinition);
          setStep("validate");
          setRunning(false);
        },
        onError: (err) => { setError(err); setRunning(false); },
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
      setRunning(false);
    }
  };

  return (
    <div>
      <div className="mb-8">
        <h1 className="font-heading text-xl font-bold text-text-primary">FBDI Studio</h1>
        <p className="mt-1 text-sm text-text-muted">Generate Oracle FBDI file definitions from natural language</p>
      </div>

      <FusionConnectionBanner />

      <div className="card mb-6">
        <StepBar current={step} />
      </div>

      {/* Step 1: Describe */}
      {step === "describe" && (
        <div className="card max-w-2xl">
          <h3 className="font-heading text-sm font-semibold text-text-primary mb-4">
            What FBDI file do you need?
          </h3>
          <textarea
            className="input w-full resize-none"
            rows={5}
            placeholder="e.g. Generate an FBDI template to import AP invoices with header and lines..."
            value={instruction}
            onChange={(e) => setInstruction(e.target.value)}
          />
          <p className="mt-1.5 text-xs text-text-faint">
            Describe the Oracle Fusion module, data entities, and specific fields.
          </p>
          <div className="mt-5 flex items-center justify-between border-t border-border pt-4">
            <div className="flex items-center gap-3">
              <label className="text-xs font-medium text-text-muted">Format</label>
              <select className="input py-1.5 text-xs" value={outputFormat} onChange={(e) => setOutputFormat(e.target.value as "json" | "csv")}>
                <option value="json">JSON Definition</option>
                <option value="csv">CSV Template</option>
              </select>
            </div>
            <button className="btn-primary" onClick={handleGenerate} disabled={!instruction.trim()}>
              Generate FBDI
            </button>
          </div>
        </div>
      )}

      {/* Step 2: Generating */}
      {step === "review" && running && (
        <div className="card max-w-2xl">
          <div className="flex items-center gap-2 mb-4">
            <div className="spinner" />
            <span className="text-sm font-medium text-text-secondary">Generating FBDI definition...</span>
          </div>
          {progress.length > 0 && (
            <div className="space-y-1 rounded-card bg-bg p-3 border border-border">
              {progress.map((p, i) => (
                <p key={i} className="text-xs text-text-muted">{p}</p>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Step 3: Review */}
      {step === "validate" && result && (
        <div>
          {result.warnings.length > 0 && (
            <div className="mb-4 rounded-card border border-warning/20 bg-warning/5 p-4">
              <p className="text-sm font-semibold text-warning mb-1">Warnings</p>
              {result.warnings.map((w, i) => (
                <p key={i} className="text-xs text-warning/80">{w}</p>
              ))}
            </div>
          )}

          <div className="card">
            <div className="flex items-center justify-between mb-5">
              <div>
                <h3 className="font-heading text-sm font-semibold text-text-primary">{result.template_id}</h3>
                <p className="text-xs text-text-faint">{result.sheets?.length ?? 0} sheet(s)</p>
              </div>
              <button className="btn-primary" onClick={() => setStep("complete")}>Accept & Export</button>
            </div>

            {result.sheets?.map((sheet) => (
              <div key={sheet.name} className="mb-5 last:mb-0">
                <div className="mb-2 flex items-center gap-2">
                  <span className="text-sm font-medium text-text-secondary">{sheet.name}</span>
                  <span className="text-xs text-text-faint">{sheet.columns?.length ?? 0} columns</span>
                </div>
                <div className="rounded-card border border-border overflow-x-auto">
                  <table className="min-w-full text-sm">
                    <thead>
                      <tr className="border-b border-border">
                        <th className="px-4 py-2.5 text-left text-xs font-semibold uppercase tracking-wider text-text-faint">Column</th>
                        <th className="px-4 py-2.5 text-left text-xs font-semibold uppercase tracking-wider text-text-faint">Type</th>
                        <th className="px-4 py-2.5 text-left text-xs font-semibold uppercase tracking-wider text-text-faint">Required</th>
                      </tr>
                    </thead>
                    <tbody>
                      {sheet.columns?.map((col) => (
                        <tr key={col.name} className="border-b border-border last:border-b-0">
                          <td className="px-4 py-2 font-mono text-xs text-text-secondary">{col.name}</td>
                          <td className="px-4 py-2 text-xs text-text-muted">{col.data_type}</td>
                          <td className="px-4 py-2">
                            <span className={`text-xs font-medium ${col.required ? "text-danger" : "text-text-faint"}`}>
                              {col.required ? "Required" : "Optional"}
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            ))}
          </div>

          <button className="btn-ghost mt-4 text-xs" onClick={() => { setStep("describe"); setResult(null); }}>
            Start Over
          </button>
        </div>
      )}

      {/* Step 4: Complete */}
      {step === "complete" && (
        <div className="card max-w-lg">
          <div className="text-center py-6">
            <div className="text-success text-3xl mb-3">{"\u2713"}</div>
            <h3 className="font-heading text-base font-semibold text-text-primary">FBDI Definition Ready</h3>
            <p className="mt-1 text-sm text-text-muted">
              Template <span className="font-mono text-text-secondary">{result?.template_id}</span> generated.
            </p>
            <div className="mt-4 flex justify-center gap-3">
              <button
                className="btn-primary"
                onClick={() => {
                  const blob = new Blob([JSON.stringify(result, null, 2)], { type: "application/json" });
                  const url = URL.createObjectURL(blob);
                  const a = document.createElement("a");
                  a.href = url;
                  a.download = `${result?.template_id ?? "fbdi"}.json`;
                  a.click();
                  URL.revokeObjectURL(url);
                }}
              >
                Download JSON
              </button>
              <button className="btn-secondary" onClick={() => { setStep("describe"); setResult(null); setInstruction(""); }}>
                New Template
              </button>
            </div>
          </div>
        </div>
      )}

      {error && (
        <div className="mt-4 rounded-card border border-danger/20 bg-danger/5 p-4">
          <p className="text-sm font-semibold text-danger">Generation Failed</p>
          <p className="mt-0.5 text-xs text-danger/80">{error}</p>
          <button className="btn-ghost mt-2 text-xs text-danger" onClick={() => { setError(""); setStep("describe"); }}>Try Again</button>
        </div>
      )}
    </div>
  );
}
