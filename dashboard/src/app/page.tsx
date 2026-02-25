"use client";

import { useEffect, useState } from "react";
import { getUsageStats, getHealth, getAuditLogs } from "@/lib/api";
import type { UsageStats, HealthResponse, AuditLogEntry } from "@/lib/api";

interface StatCardProps {
  title: string;
  value: string | number;
  description: string;
  color: string;
}

function StatCard({ title, value, description, color }: StatCardProps) {
  return (
    <div className="card">
      <div className="flex items-center justify-between">
        <p className="text-sm font-medium text-gray-400">{title}</p>
        <div className={`h-2 w-2 rounded-full ${color}`} />
      </div>
      <p className="mt-2 text-3xl font-bold tracking-tight text-white">
        {value}
      </p>
      <p className="mt-1 text-sm text-gray-500">{description}</p>
    </div>
  );
}

function statusBadge(status: string) {
  const map: Record<string, string> = {
    allowed: "badge-green",
    masked: "badge-yellow",
    blocked: "badge-red",
    ok: "badge-green",
    error: "badge-red",
  };
  return (
    <span className={map[status] ?? "badge-gray"}>{status}</span>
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
      getAuditLogs({ pageSize: 10 }).then((r) => setActivity(r.entries ?? [])),
    ]).finally(() => setLoading(false));
  }, []);

  return (
    <div>
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">Dashboard</h1>
          <p className="mt-1 text-sm text-gray-400">
            Autonomous Fusion Platform overview
          </p>
        </div>
        {health && (
          <div className="flex items-center gap-2 rounded-md border border-gray-800 bg-gray-900 px-3 py-1.5">
            <div className="h-2 w-2 rounded-full bg-green-500" />
            <span className="text-xs text-gray-400">
              Gateway {health.version ?? "v1"} &mdash; {health.uptime ?? "up"}
            </span>
          </div>
        )}
      </div>

      {/* Stats */}
      <div className="mt-6 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          title="Total Requests"
          value={loading ? "..." : stats.totalRequests.toLocaleString()}
          description="All-time gateway requests"
          color="bg-indigo-500"
        />
        <StatCard
          title="Masked Items"
          value={loading ? "..." : stats.maskedItems.toLocaleString()}
          description="PII items sanitized"
          color="bg-yellow-500"
        />
        <StatCard
          title="Policy Blocks"
          value={loading ? "..." : stats.policyBlocks.toLocaleString()}
          description="Requests blocked by policy"
          color="bg-red-500"
        />
        <StatCard
          title="Active Sessions"
          value={loading ? "..." : stats.activeSessions.toLocaleString()}
          description="Currently active sessions"
          color="bg-green-500"
        />
      </div>

      {/* System Health */}
      <div className="mt-8 grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="card">
          <h3 className="card-header">Gateway</h3>
          <div className="flex items-center gap-2">
            <div className="h-3 w-3 rounded-full bg-green-500" />
            <span className="text-sm text-gray-300">Healthy</span>
          </div>
          <p className="mt-2 text-xs text-gray-500">Port 8080</p>
        </div>
        <div className="card">
          <h3 className="card-header">Agent Service</h3>
          <div className="flex items-center gap-2">
            <div className="h-3 w-3 rounded-full bg-green-500" />
            <span className="text-sm text-gray-300">Healthy</span>
          </div>
          <p className="mt-2 text-xs text-gray-500">Port 8000</p>
        </div>
        <div className="card">
          <h3 className="card-header">Redis</h3>
          <div className="flex items-center gap-2">
            <div className="h-3 w-3 rounded-full bg-green-500" />
            <span className="text-sm text-gray-300">Connected</span>
          </div>
          <p className="mt-2 text-xs text-gray-500">Port 6379</p>
        </div>
      </div>

      {/* Recent Activity */}
      <div className="mt-8">
        <h2 className="text-lg font-semibold text-white">Recent Activity</h2>
        <div className="mt-4 overflow-x-auto rounded-lg border border-gray-800">
          <table className="min-w-full divide-y divide-gray-800 text-sm">
            <thead className="bg-gray-900">
              <tr>
                <th className="px-4 py-3 text-left font-medium text-gray-400">
                  Timestamp
                </th>
                <th className="px-4 py-3 text-left font-medium text-gray-400">
                  Action
                </th>
                <th className="px-4 py-3 text-left font-medium text-gray-400">
                  User
                </th>
                <th className="px-4 py-3 text-left font-medium text-gray-400">
                  Status
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-800/50">
              {activity.length === 0 && !loading && (
                <tr>
                  <td
                    colSpan={4}
                    className="px-4 py-8 text-center text-gray-500"
                  >
                    No activity recorded yet. Gateway requests will appear here.
                  </td>
                </tr>
              )}
              {activity.map((row) => (
                <tr key={row.id} className="hover:bg-gray-900/50">
                  <td className="whitespace-nowrap px-4 py-3 font-mono text-gray-500">
                    {row.timestamp}
                  </td>
                  <td className="px-4 py-3 text-gray-300">{row.action}</td>
                  <td className="px-4 py-3 text-gray-500">{row.user}</td>
                  <td className="px-4 py-3">{statusBadge(row.status)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
