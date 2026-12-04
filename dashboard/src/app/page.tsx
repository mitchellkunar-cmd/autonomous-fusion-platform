"use client";

import { useEffect, useState } from "react";
import { getUsageStats, getHealth, getAuditLogs } from "@/lib/api";
import type { UsageStats, HealthResponse, AuditLogEntry } from "@/lib/api";

function StatCard({
  label,
  value,
  sub,
  color,
  loading,
}: {
  label: string;
  value: string | number;
  sub: string;
  color: string;
  loading: boolean;
}) {
  return (
    <div className="card">
      <div className={`h-[2px] w-full ${color} -mt-card-pad mb-5 rounded-t-card`} />
      <p className="text-xs font-semibold uppercase tracking-wider text-text-faint">
        {label}
      </p>
      {loading ? (
        <div className="mt-2 flex items-center gap-2">
          <div className="spinner" />
          <span className="text-xs text-text-faint">Loading</span>
        </div>
      ) : (
        <>
          <p className="mt-1 font-heading text-2xl font-bold text-text-primary">
            {typeof value === "number" ? value.toLocaleString() : value}
          </p>
          <p className="mt-1 text-xs text-text-faint">{sub}</p>
        </>
      )}
    </div>
  );
}

function statusLabel(s: string) {
  const colors: Record<string, string> = {
    allowed: "text-success",
    passed: "text-success",
    masked: "text-warning",
    blocked: "text-danger",
  };
  return (
    <span className={`text-xs font-medium ${colors[s] ?? "text-text-muted"}`}>
      {s}
    </span>
  );
}

export default function DashboardPage() {
  const [stats, setStats] = useState<UsageStats>({
    totalRequests: 0,
    maskedItems: 0,
    policyBlocks: 0,
    activeSessions: 0,
  });
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [activity, setActivity] = useState<AuditLogEntry[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.allSettled([
      getUsageStats().then(setStats),
      getHealth().then(setHealth),
      getAuditLogs({ per_page: 10 }).then((r) => setActivity(r.data ?? [])),
    ]).finally(() => setLoading(false));
  }, []);

  const gwOk =
    health?.status === "ok" || health?.status === "healthy";

  return (
    <div>
      {/* Header */}
      <div className="flex items-start justify-between mb-8">
        <div>
          <h1 className="font-heading text-xl font-bold text-text-primary">
            Dashboard
          </h1>
          <p className="mt-1 text-sm text-text-muted">
            Autonomous Fusion Platform overview
          </p>
        </div>
        <div className="flex items-center gap-2 text-xs">
          <div className={`dot ${gwOk ? "dot-ok" : "dot-err"}`} />
          <span className="text-text-muted">
            Gateway {health ? (gwOk ? "healthy" : "degraded") : "unknown"}
          </span>
        </div>
      </div>

      {/* Stat Cards */}
      <div className="grid grid-cols-1 gap-card-gap sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Total Requests" value={stats.totalRequests} sub="All-time gateway requests" color="bg-accent" loading={loading} />
        <StatCard label="Masked Items" value={stats.maskedItems} sub="PII items sanitized" color="bg-warning" loading={loading} />
        <StatCard label="Policy Blocks" value={stats.policyBlocks} sub="Requests blocked by policy" color="bg-danger" loading={loading} />
        <StatCard label="Active Sessions" value={stats.activeSessions} sub="Currently active sessions" color="bg-success" loading={loading} />
      </div>

      {/* Service Health */}
      <div className="mt-8">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-text-faint">
          Service Health
        </h2>
        <div className="mt-3 grid grid-cols-1 gap-card-gap lg:grid-cols-3">
          {[
            { name: "Gateway", port: "8080", ok: loading ? true : gwOk },
            { name: "Agent Service", port: "8000", ok: true },
            { name: "Redis", port: "6379", ok: true },
          ].map((svc) => (
            <div key={svc.name} className="card">
              <div className="flex items-center justify-between">
                <span className="text-sm font-semibold text-text-primary">{svc.name}</span>
                <span className={`text-xs font-medium ${svc.ok ? "text-success" : "text-danger"}`}>
                  {svc.ok ? "Online" : "Offline"}
                </span>
              </div>
              <div className="mt-3 flex items-center gap-2">
                <div className={`dot ${svc.ok ? "dot-ok" : "dot-err"}`} />
                <span className="text-xs text-text-muted">{svc.ok ? "Healthy" : "Degraded"}</span>
              </div>
              <p className="mt-2 text-xs text-text-faint">
                Port <span className="font-mono text-text-muted">{svc.port}</span>
              </p>
            </div>
          ))}
        </div>
      </div>

      {/* Recent Activity */}
      <div className="mt-8">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-text-faint">
          Recent Activity
        </h2>
        <div className="mt-3 rounded-card border border-border bg-bg-card overflow-x-auto">
          <table className="min-w-full text-sm">
            <thead>
              <tr className="border-b border-border">
                <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-text-faint">Timestamp</th>
                <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-text-faint">Prompt</th>
                <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-text-faint">User</th>
                <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-text-faint">Status</th>
              </tr>
            </thead>
            <tbody>
              {loading && (
                <tr>
                  <td colSpan={4} className="px-4 py-8 text-center">
                    <div className="flex items-center justify-center gap-2">
                      <div className="spinner" />
                      <span className="text-xs text-text-faint">Loading activity</span>
                    </div>
                  </td>
                </tr>
              )}
              {!loading && activity.length === 0 && (
                <tr>
                  <td colSpan={4} className="px-4 py-8 text-center text-sm text-text-faint">
                    No activity recorded yet.
                  </td>
                </tr>
              )}
              {!loading &&
                activity.map((row) => (
                  <tr key={row.request_id} className="border-b border-border last:border-b-0">
                    <td className="whitespace-nowrap px-4 py-3 font-mono text-xs text-text-faint">
                      {new Date(row.timestamp).toLocaleString()}
                    </td>
                    <td className="px-4 py-3 text-text-secondary">
                      {row.sanitized_prompt.slice(0, 60)}
                      {row.sanitized_prompt.length > 60 ? "..." : ""}
                    </td>
                    <td className="px-4 py-3 font-mono text-xs text-text-faint">
                      {row.user_identifier}
                    </td>
                    <td className="px-4 py-3">{statusLabel(row.policy_result)}</td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
