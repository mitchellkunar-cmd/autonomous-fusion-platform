"use client";

import { useState } from "react";
import { runFbdi, streamJob } from "@/lib/api";

type Step = "describe" | "review" | "validate" | "complete";

interface FileDefinition {
  template_id: string;
  sheets: Array<{
    name: string;
    columns: Array<{ name: string; data_type: string; required: boolean }>;
  }>;
  warnings: string[];
}

export default function FbdiStudioPage() {
  const [step, setStep] = useState<Step>("describe");
  const [instruction, setInstruction] = useState("");
  const [outputFormat, setOutputFormat] = useState<"json" | "csv">("json");
  const [progress, setProgress] = useState<string[]>([]);
  const [result, setResult] = useState<FileDefinition | null>(null);
  const [error, setError] = useState("");
  const [running, setRunning] = useState(false);

  const handleGenerate = async () => {
    if (!instruction.trim()) return;
    setRunning(true);
    setError("");
    setProgress([]);
    setStep("review");

    try {
      const { job_id } = await runFbdi({
        instruction: instruction.trim(),
        output_format: outputFormat,
      });

      streamJob(job_id, {
        onProgress: (msg) => setProgress((p) => [...p, msg]),
        onComplete: (data) => {
          const d = data as Record<string, unknown>;
          setResult(d.file_definition as FileDefinition);
          setStep("validate");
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

  const stepIndicator = (s: Step, label: string, num: number) => {
    const isActive = s === step;
    const isDone =
      (s === "describe" && step !== "describe") ||
      (s === "review" && (step === "validate" || step === "complete")) ||
      (s === "validate" && step === "complete");
    return (
      <div className="flex items-center gap-2">
        <div
          className={`flex h-7 w-7 items-center justify-center rounded-full text-xs font-bold ${
            isActive
              ? "bg-indigo-600 text-white"
              : isDone
                ? "bg-green-600 text-white"
                : "bg-gray-800 text-gray-500"
          }`}
        >
          {isDone ? "\u2713" : num}
        </div>
        <span
          className={`text-sm ${isActive ? "text-white" : "text-gray-500"}`}
        >
          {label}
        </span>
      </div>
    );
  };

  return (
    <div>
      <h1 className="text-2xl font-bold text-white">FBDI Studio</h1>
      <p className="mt-1 text-sm text-gray-400">
        Generate Oracle FBDI file definitions from natural language
      </p>

      {/* Step Indicator */}
      <div className="mt-6 flex items-center gap-8">
        {stepIndicator("describe", "Describe", 1)}
        <div className="h-px flex-1 bg-gray-800" />
        {stepIndicator("review", "Generate", 2)}
        <div className="h-px flex-1 bg-gray-800" />
        {stepIndicator("validate", "Review", 3)}
        <div className="h-px flex-1 bg-gray-800" />
        {stepIndicator("complete", "Export", 4)}
      </div>

      {/* Step Content */}
      <div className="mt-8">
        {step === "describe" && (
          <div className="card max-w-2xl">
            <h3 className="card-header">What FBDI file do you need?</h3>
            <textarea
              className="input w-full"
              rows={4}
              placeholder="e.g. Generate an FBDI template to import AP invoices with header and lines..."
              value={instruction}
              onChange={(e) => setInstruction(e.target.value)}
            />
            <div className="mt-4 flex items-center justify-between">
              <div className="flex items-center gap-3">
                <label className="text-xs text-gray-500">Output:</label>
                <select
                  className="input text-xs"
                  value={outputFormat}
                  onChange={(e) =>
                    setOutputFormat(e.target.value as "json" | "csv")
                  }
                >
                  <option value="json">JSON</option>
                  <option value="csv">CSV</option>
                </select>
              </div>
              <button
                className="btn-primary"
                onClick={handleGenerate}
                disabled={!instruction.trim()}
              >
                Generate
              </button>
            </div>
          </div>
        )}

        {step === "review" && running && (
          <div className="card max-w-2xl">
            <h3 className="card-header">Generating FBDI definition...</h3>
            <div className="space-y-1">
              {progress.map((p, i) => (
                <p key={i} className="text-sm text-gray-400">
                  {p}
                </p>
              ))}
              <div className="flex items-center gap-2">
                <div className="h-2 w-2 animate-pulse rounded-full bg-indigo-500" />
                <span className="text-xs text-indigo-400">Working...</span>
              </div>
            </div>
          </div>
        )}

        {step === "validate" && result && (
          <div>
            <div className="card">
              <div className="flex items-center justify-between">
                <h3 className="card-header">
                  Template: {result.template_id}
                </h3>
                <button
                  className="btn-primary text-xs"
                  onClick={() => setStep("complete")}
                >
                  Accept & Export
                </button>
              </div>

              {result.warnings.length > 0 && (
                <div className="mb-4 rounded-md border border-yellow-800 bg-yellow-900/20 p-3">
                  <p className="text-sm font-medium text-yellow-400">
                    Warnings
                  </p>
                  {result.warnings.map((w, i) => (
                    <p key={i} className="text-xs text-yellow-300">
                      {w}
                    </p>
                  ))}
                </div>
              )}

              {result.sheets?.map((sheet) => (
                <div key={sheet.name} className="mt-4">
                  <p className="text-sm font-medium text-gray-300">
                    {sheet.name}
                  </p>
                  <div className="mt-2 overflow-x-auto rounded border border-gray-800">
                    <table className="min-w-full text-xs">
                      <thead className="bg-gray-800">
                        <tr>
                          <th className="px-3 py-2 text-left text-gray-400">
                            Column
                          </th>
                          <th className="px-3 py-2 text-left text-gray-400">
                            Type
                          </th>
                          <th className="px-3 py-2 text-left text-gray-400">
                            Required
                          </th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-gray-800/50">
                        {sheet.columns?.map((col) => (
                          <tr key={col.name}>
                            <td className="px-3 py-2 text-gray-300">
                              {col.name}
                            </td>
                            <td className="px-3 py-2 text-gray-500">
                              {col.data_type}
                            </td>
                            <td className="px-3 py-2">
                              {col.required ? (
                                <span className="badge-red">Required</span>
                              ) : (
                                <span className="badge-gray">Optional</span>
                              )}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              ))}
            </div>

            <div className="mt-4 flex gap-3">
              <button
                className="btn-secondary"
                onClick={() => {
                  setStep("describe");
                  setResult(null);
                }}
              >
                Start Over
              </button>
            </div>
          </div>
        )}

        {step === "complete" && (
          <div className="card max-w-lg text-center">
            <div className="text-4xl">&#10003;</div>
            <h3 className="mt-2 text-lg font-semibold text-white">
              FBDI Definition Ready
            </h3>
            <p className="mt-1 text-sm text-gray-400">
              Template {result?.template_id} has been generated.
            </p>
            <div className="mt-4 flex justify-center gap-3">
              <button
                className="btn-primary text-xs"
                onClick={() => {
                  const blob = new Blob(
                    [JSON.stringify(result, null, 2)],
                    { type: "application/json" }
                  );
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
              <button
                className="btn-secondary text-xs"
                onClick={() => {
                  setStep("describe");
                  setResult(null);
                  setInstruction("");
                }}
              >
                New Template
              </button>
            </div>
          </div>
        )}

        {error && (
          <div className="mt-4 rounded-md border border-red-800 bg-red-900/20 p-4">
            <p className="text-sm text-red-400">{error}</p>
            <button
              className="btn-secondary mt-2 text-xs"
              onClick={() => {
                setError("");
                setStep("describe");
              }}
            >
              Try Again
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
