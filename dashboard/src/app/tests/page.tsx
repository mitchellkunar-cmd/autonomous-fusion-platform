"use client";

import { useEffect, useState } from "react";
import { runTest, listJobs, streamJob } from "@/lib/api";
import type { AgentJob } from "@/lib/api";

type Tab = "run" | "results" | "suites";

interface SuiteEntry {
  id: string;
  display_name: string;
  module: string;
  test_count: number;
}

const builtInSuites: SuiteEntry[] = [
  {
    id: "scm-inventory-baseline",
    display_name: "SCM Inventory Baseline",
    module: "scm_inventory",
    test_count: 5,
  },
  {
    id: "erp-financials-baseline",
    display_name: "ERP Financials Baseline",
    module: "erp_financials",
    test_count: 4,
  },
];

export default function TestCenterPage() {
  const [tab, setTab] = useState<Tab>("run");
  const [suiteId, setSuiteId] = useState("");
  const [planJson, setPlanJson] = useState("");
  const [running, setRunning] = useState(false);
  const [progress, setProgress] = useState<string[]>([]);
  const [result, setResult] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState("");
  const [jobs, setJobs] = useState<AgentJob[]>([]);

  useEffect(() => {
    if (tab === "results") {
      listJobs(50)
        .then((all) => setJobs(all.filter((j) => j.agent_type === "test")))
        .catch(() => {});
    }
  }, [tab]);

  const handleRun = async (mode: "suite" | "plan") => {
    setRunning(true);
    setError("");
    setProgress([]);
    setResult(null);

    try {
      const body =
        mode === "suite"
          ? { suite_id: suiteId }
          : { plan_json: JSON.parse(planJson) };
      const { job_id } = await runTest(body);

      streamJob(job_id, {
        onProgress: (msg) => setProgress((p) => [...p, msg]),
        onComplete: (data) => {
          setResult(data as Record<string, unknown>);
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

  const tabClass = (t: Tab) =>
    `px-4 py-2 text-sm font-medium border-b-2 transition-colors ${
      tab === t
        ? "border-indigo-500 text-indigo-400"
        : "border-transparent text-gray-500 hover:text-gray-300"
    }`;

  return (
    <div>
      <h1 className="text-2xl font-bold text-white">Test Center</h1>
      <p className="mt-1 text-sm text-gray-400">
        Run tests, view results, and manage regression suites
      </p>

      {/* Tabs */}
      <div className="mt-6 flex border-b border-gray-800">
        <button className={tabClass("run")} onClick={() => setTab("run")}>
          Run Tests
        </button>
        <button
          className={tabClass("results")}
          onClick={() => setTab("results")}
        >
          Results
        </button>
        <button
          className={tabClass("suites")}
          onClick={() => setTab("suites")}
        >
          Regression Suites
        </button>
      </div>

      {/* Run Tests Tab */}
      {tab === "run" && (
        <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-2">
          {/* Run from suite */}
          <div className="card">
            <h3 className="card-header">Run Regression Suite</h3>
            <select
              className="input w-full"
              value={suiteId}
              onChange={(e) => setSuiteId(e.target.value)}
            >
              <option value="">Select a suite...</option>
              {builtInSuites.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.display_name} ({s.test_count} tests)
                </option>
              ))}
            </select>
            <button
              className="btn-primary mt-4 w-full"
              onClick={() => handleRun("suite")}
              disabled={running || !suiteId}
            >
              Run Suite
            </button>
          </div>

          {/* Run from plan JSON */}
          <div className="card">
            <h3 className="card-header">Run from Plan JSON</h3>
            <textarea
              className="input w-full font-mono text-xs"
              rows={6}
              placeholder='Paste a test plan or setup plan JSON here...'
              value={planJson}
              onChange={(e) => setPlanJson(e.target.value)}
            />
            <button
              className="btn-primary mt-4 w-full"
              onClick={() => handleRun("plan")}
              disabled={running || !planJson.trim()}
            >
              Run Plan
            </button>
          </div>
        </div>
      )}

      {/* Progress */}
      {running && (
        <div className="mt-4 border-l-2 border-indigo-600 pl-4">
          {progress.map((p, i) => (
            <p key={i} className="text-xs text-gray-500">
              {p}
            </p>
          ))}
          <div className="mt-1 flex items-center gap-2">
            <div className="h-1.5 w-1.5 animate-pulse rounded-full bg-indigo-500" />
            <span className="text-xs text-indigo-400">Running tests...</span>
          </div>
        </div>
      )}

      {/* Result */}
      {result && (
        <div className="card mt-4">
          <h3 className="card-header">Test Results</h3>
          <pre className="max-h-96 overflow-auto rounded bg-gray-800 p-4 text-xs text-gray-300">
            {JSON.stringify(result, null, 2)}
          </pre>
        </div>
      )}

      {error && (
        <div className="mt-4 rounded-md border border-red-800 bg-red-900/20 p-4">
          <p className="text-sm text-red-400">{error}</p>
        </div>
      )}

      {/* Results Tab */}
      {tab === "results" && (
        <div className="mt-6">
          <div className="overflow-x-auto rounded-lg border border-gray-800">
            <table className="min-w-full divide-y divide-gray-800 text-sm">
              <thead className="bg-gray-900">
                <tr>
                  <th className="px-4 py-3 text-left text-gray-400">Job ID</th>
                  <th className="px-4 py-3 text-left text-gray-400">Status</th>
                  <th className="px-4 py-3 text-left text-gray-400">
                    Created
                  </th>
                  <th className="px-4 py-3 text-left text-gray-400">
                    Progress
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-800/50">
                {jobs.length === 0 && (
                  <tr>
                    <td
                      colSpan={4}
                      className="px-4 py-8 text-center text-gray-500"
                    >
                      No test runs recorded yet.
                    </td>
                  </tr>
                )}
                {jobs.map((j) => (
                  <tr key={j.id} className="hover:bg-gray-900/50">
                    <td className="px-4 py-3 font-mono text-xs text-gray-400">
                      {j.id.slice(0, 12)}...
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={
                          j.status === "completed"
                            ? "badge-green"
                            : j.status === "failed"
                              ? "badge-red"
                              : j.status === "running"
                                ? "badge-blue"
                                : "badge-gray"
                        }
                      >
                        {j.status}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-xs text-gray-500">
                      {new Date(j.created_at).toLocaleString()}
                    </td>
                    <td className="px-4 py-3 text-xs text-gray-500">
                      {j.progress.length > 0
                        ? j.progress[j.progress.length - 1]
                        : "--"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Suites Tab */}
      {tab === "suites" && (
        <div className="mt-6 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {builtInSuites.map((s) => (
            <div key={s.id} className="card">
              <h3 className="text-sm font-semibold text-white">
                {s.display_name}
              </h3>
              <p className="mt-1 text-xs text-gray-500">Module: {s.module}</p>
              <p className="text-xs text-gray-500">{s.test_count} tests</p>
              <button
                className="btn-secondary mt-3 w-full text-xs"
                onClick={() => {
                  setSuiteId(s.id);
                  setTab("run");
                }}
              >
                Run Suite
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
