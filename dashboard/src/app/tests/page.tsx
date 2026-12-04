"use client";

import { useEffect, useState } from "react";
import { runTest, listJobs, pollJob } from "@/lib/api";
import type { AgentJob } from "@/lib/api";
import { useFusionConnection } from "@/lib/fusion-connection";
import FusionConnectionBanner from "@/components/FusionConnectionBanner";

type Tab = "run" | "results" | "suites";

interface TestResult {
  summary?: string;
  tests?: Array<{
    name: string;
    status: "passed" | "failed" | "skipped";
    duration_ms?: number;
    message?: string;
  }>;
  passed?: number;
  failed?: number;
  skipped?: number;
  total?: number;
  [key: string]: unknown;
}

const builtInSuites = [
  { id: "scm-inventory-baseline", display_name: "SCM Inventory Baseline", module: "scm_inventory", test_count: 5 },
  { id: "erp-financials-baseline", display_name: "ERP Financials Baseline", module: "erp_financials", test_count: 4 },
];

export default function TestCenterPage() {
  const [tab, setTab] = useState<Tab>("run");
  const [suiteId, setSuiteId] = useState("");
  const [planJson, setPlanJson] = useState("");
  const [running, setRunning] = useState(false);
  const [progress, setProgress] = useState<string[]>([]);
  const [result, setResult] = useState<TestResult | null>(null);
  const [error, setError] = useState("");
  const [jobs, setJobs] = useState<AgentJob[]>([]);
  const { url: fusionUrl, username: fusionUsername, password: fusionPassword, connected: fusionConnected } = useFusionConnection();

  useEffect(() => {
    if (tab === "results") {
      listJobs(50)
        .then((all) => setJobs(all.filter((j) => j.agent_type === "test")))
        .catch(() => {});
    }
  }, [tab]);

  const handleRun = async (mode: "suite" | "plan") => {
    if (!fusionConnected) {
      setError("Connect to Fusion in the Workspace tab before running tests.");
      return;
    }
    setRunning(true);
    setError("");
    setProgress([]);
    setResult(null);
    try {
      const base = mode === "suite" ? { suite_id: suiteId } : { plan_json: JSON.parse(planJson) };
      const body = {
        ...base,
        fusion_base_url: fusionUrl,
        fusion_username: fusionUsername,
        fusion_password: fusionPassword,
      };
      const { job_id } = await runTest(body);
      pollJob(job_id, {
        onProgress: (msg) => setProgress((p) => [...p, msg]),
        onComplete: (data) => { setResult(data as TestResult); setRunning(false); },
        onError: (err) => { setError(err); setRunning(false); },
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
      setRunning(false);
    }
  };

  const passRate = result && (result.total ?? 0) > 0
    ? Math.round(((result.passed ?? 0) / (result.total ?? 1)) * 100) : null;

  const tabs: { key: Tab; label: string }[] = [
    { key: "run", label: "Run Tests" },
    { key: "results", label: "Results" },
    { key: "suites", label: "Regression Suites" },
  ];

  return (
    <div>
      <div className="mb-8">
        <h1 className="font-heading text-xl font-bold text-text-primary">Test Center</h1>
        <p className="mt-1 text-sm text-text-muted">Run tests, view results, and manage regression suites</p>
      </div>

      <FusionConnectionBanner />

      {/* Tabs */}
      <div className="flex gap-0 border-b border-border mb-6">
        {tabs.map((t) => (
          <button
            key={t.key}
            className={`px-4 py-2.5 text-sm font-medium transition-colors ${
              tab === t.key
                ? "text-text-primary border-b-2 border-accent -mb-px"
                : "text-text-faint hover:text-text-muted"
            }`}
            onClick={() => setTab(t.key)}
          >
            {t.label}
          </button>
        ))}
      </div>

      {/* Run tab */}
      {tab === "run" && (
        <div>
          <div className="grid grid-cols-1 gap-card-gap lg:grid-cols-2">
            {/* Suite runner */}
            <div className="card">
              <h3 className="font-heading text-sm font-semibold text-text-primary mb-4">Run Regression Suite</h3>
              <label className="mb-1.5 block text-xs font-medium text-text-muted">Select Suite</label>
              <select className="input w-full" value={suiteId} onChange={(e) => setSuiteId(e.target.value)}>
                <option value="">Choose a regression suite...</option>
                {builtInSuites.map((s) => (
                  <option key={s.id} value={s.id}>{s.display_name} ({s.test_count} tests)</option>
                ))}
              </select>
              <div className="mt-4 border-t border-border pt-4">
                <button className="btn-primary w-full" onClick={() => handleRun("suite")} disabled={running || !suiteId}>
                  {running ? "Running..." : "Run Suite"}
                </button>
              </div>
            </div>

            {/* Plan JSON runner */}
            <div className="card">
              <h3 className="font-heading text-sm font-semibold text-text-primary mb-4">Run from Plan JSON</h3>
              <label className="mb-1.5 block text-xs font-medium text-text-muted">Test Plan JSON</label>
              <textarea
                className="input w-full resize-none font-mono text-xs"
                rows={7}
                placeholder={'{\n  "plan_name": "...",\n  "steps": [...]\n}'}
                value={planJson}
                onChange={(e) => setPlanJson(e.target.value)}
              />
              <div className="mt-4 border-t border-border pt-4">
                <button className="btn-primary w-full" onClick={() => handleRun("plan")} disabled={running || !planJson.trim()}>
                  {running ? "Running..." : "Run Plan"}
                </button>
              </div>
            </div>
          </div>

          {/* Progress */}
          {running && (
            <div className="card mt-4">
              <div className="flex items-center gap-2 mb-2">
                <div className="spinner" />
                <span className="text-sm font-medium text-text-secondary">Running tests...</span>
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

          {error && (
            <div className="mt-4 rounded-card border border-danger/20 bg-danger/5 p-4">
              <p className="text-sm font-semibold text-danger">Test Run Failed</p>
              <p className="mt-0.5 text-xs text-danger/80">{error}</p>
            </div>
          )}

          {/* Results */}
          {result && (
            <div className="card mt-4">
              <div className="flex items-center justify-between mb-4">
                <h3 className="font-heading text-sm font-semibold text-text-primary">Test Results</h3>
                {passRate !== null && (
                  <span className={`text-xs font-medium ${passRate >= 80 ? "text-success" : passRate >= 50 ? "text-warning" : "text-danger"}`}>
                    {passRate}% pass rate
                  </span>
                )}
              </div>

              {(result.total != null) && (
                <div className="grid grid-cols-3 gap-3 mb-4">
                  <div className="rounded-card bg-bg p-3 text-center border border-border">
                    <p className="font-heading text-lg font-bold text-success">{result.passed ?? 0}</p>
                    <p className="text-xs text-text-faint">Passed</p>
                  </div>
                  <div className="rounded-card bg-bg p-3 text-center border border-border">
                    <p className="font-heading text-lg font-bold text-danger">{result.failed ?? 0}</p>
                    <p className="text-xs text-text-faint">Failed</p>
                  </div>
                  <div className="rounded-card bg-bg p-3 text-center border border-border">
                    <p className="font-heading text-lg font-bold text-text-muted">{result.skipped ?? 0}</p>
                    <p className="text-xs text-text-faint">Skipped</p>
                  </div>
                </div>
              )}

              {result.summary && (
                <div className="mb-4 rounded-card border border-accent/20 bg-accent/5 p-4">
                  <p className="text-[10px] font-semibold uppercase tracking-wider text-accent mb-1">AI Test Analysis</p>
                  <p className="text-sm leading-relaxed text-text-secondary">{result.summary}</p>
                </div>
              )}

              {result.tests && result.tests.length > 0 && (
                <div className="rounded-card border border-border overflow-x-auto">
                  <table className="min-w-full text-sm">
                    <thead>
                      <tr className="border-b border-border">
                        <th className="px-4 py-2.5 text-left text-xs font-semibold uppercase tracking-wider text-text-faint">Test</th>
                        <th className="px-4 py-2.5 text-left text-xs font-semibold uppercase tracking-wider text-text-faint">Status</th>
                        <th className="px-4 py-2.5 text-left text-xs font-semibold uppercase tracking-wider text-text-faint">Duration</th>
                        <th className="px-4 py-2.5 text-left text-xs font-semibold uppercase tracking-wider text-text-faint">Message</th>
                      </tr>
                    </thead>
                    <tbody>
                      {result.tests.map((t, i) => (
                        <tr key={i} className="border-b border-border last:border-b-0">
                          <td className="px-4 py-2 text-xs text-text-secondary">{t.name}</td>
                          <td className="px-4 py-2">
                            <span className={`text-xs font-medium ${t.status === "passed" ? "text-success" : t.status === "failed" ? "text-danger" : "text-text-faint"}`}>
                              {t.status}
                            </span>
                          </td>
                          <td className="px-4 py-2 text-xs text-text-faint">{t.duration_ms != null ? `${t.duration_ms}ms` : "--"}</td>
                          <td className="px-4 py-2 text-xs text-text-muted">{t.message ?? "--"}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              {!result.summary && !result.tests && (
                <pre className="mt-4 max-h-80 overflow-auto rounded-card bg-bg p-4 font-mono text-xs text-text-muted border border-border">
                  {JSON.stringify(result, null, 2)}
                </pre>
              )}
            </div>
          )}
        </div>
      )}

      {/* Results tab */}
      {tab === "results" && (
        <div>
          {jobs.length === 0 ? (
            <div className="card text-center py-12">
              <p className="text-sm text-text-muted">No test runs recorded</p>
              <p className="mt-1 text-xs text-text-faint">Run a suite or plan to see results here</p>
            </div>
          ) : (
            <div className="rounded-card border border-border overflow-x-auto">
              <table className="min-w-full text-sm">
                <thead>
                  <tr className="border-b border-border">
                    <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-text-faint">Job ID</th>
                    <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-text-faint">Status</th>
                    <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-text-faint">Created</th>
                    <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-text-faint">Last Progress</th>
                  </tr>
                </thead>
                <tbody>
                  {jobs.map((j) => (
                    <tr key={j.id} className="border-b border-border last:border-b-0">
                      <td className="px-4 py-3 font-mono text-xs text-text-muted">{j.id.slice(0, 12)}...</td>
                      <td className="px-4 py-3">
                        <span className={`text-xs font-medium ${j.status === "completed" ? "text-success" : j.status === "failed" ? "text-danger" : "text-accent"}`}>
                          {j.status}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-xs text-text-faint">{new Date(j.created_at).toLocaleString()}</td>
                      <td className="px-4 py-3 text-xs text-text-faint">{j.progress.length > 0 ? j.progress[j.progress.length - 1] : "--"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Suites tab */}
      {tab === "suites" && (
        <div className="grid grid-cols-1 gap-card-gap sm:grid-cols-2">
          {builtInSuites.map((s) => (
            <div key={s.id} className="card">
              <div className="flex items-center justify-between mb-3">
                <h3 className="text-sm font-semibold text-text-primary">{s.display_name}</h3>
                <span className="text-xs text-text-faint">{s.test_count} tests</span>
              </div>
              <p className="text-xs text-text-muted mb-4">{s.module}</p>
              <div className="flex items-center justify-between border-t border-border pt-3">
                <div className="flex items-center gap-1.5">
                  <div className="dot dot-ok" />
                  <span className="text-xs text-text-faint">Ready</span>
                </div>
                <button className="btn-secondary text-xs" onClick={() => { setSuiteId(s.id); setTab("run"); }}>
                  Run Suite
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
