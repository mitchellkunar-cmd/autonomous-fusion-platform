"use client";

import { useEffect, useState } from "react";
import { getUsageStats, UsageStats } from "@/lib/api";

interface StatCardProps {
  title: string;
  value: string | number;
  description: string;
}

function StatCard({ title, value, description }: StatCardProps) {
  return (
    <div className="rounded-lg border border-gray-200 bg-white p-6 shadow-sm">
      <p className="text-sm font-medium text-gray-500">{title}</p>
      <p className="mt-2 text-3xl font-bold tracking-tight">{value}</p>
      <p className="mt-1 text-sm text-gray-400">{description}</p>
    </div>
  );
}

interface ActivityRow {
  id: string;
  timestamp: string;
  action: string;
  user: string;
  status: string;
}

const placeholderActivity: ActivityRow[] = [
  {
    id: "1",
    timestamp: "2026-02-24 10:32:01",
    action: "Policy evaluation",
    user: "service-account-1",
    status: "allowed",
  },
  {
    id: "2",
    timestamp: "2026-02-24 10:31:45",
    action: "PII masking applied",
    user: "user@example.com",
    status: "masked",
  },
  {
    id: "3",
    timestamp: "2026-02-24 10:31:12",
    action: "Request blocked by policy",
    user: "external-api",
    status: "blocked",
  },
  {
    id: "4",
    timestamp: "2026-02-24 10:30:58",
    action: "Token refresh",
    user: "service-account-2",
    status: "allowed",
  },
  {
    id: "5",
    timestamp: "2026-02-24 10:30:22",
    action: "Audit log export",
    user: "admin@example.com",
    status: "allowed",
  },
];

function statusBadge(status: string) {
  const colors: Record<string, string> = {
    allowed: "bg-green-100 text-green-700",
    masked: "bg-yellow-100 text-yellow-700",
    blocked: "bg-red-100 text-red-700",
  };
  return (
    <span
      className={`inline-block rounded-full px-2 py-0.5 text-xs font-medium ${colors[status] ?? "bg-gray-100 text-gray-700"}`}
    >
      {status}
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
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getUsageStats()
      .then(setStats)
      .catch(() => {
        // Keep default zeros on error
      })
      .finally(() => setLoading(false));
  }, []);

  return (
    <div>
      <h1 className="text-2xl font-bold">Dashboard</h1>
      <p className="mt-1 text-sm text-gray-500">
        Overview of the Fusion AI Gateway
      </p>

      {/* Stats Cards */}
      <div className="mt-6 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          title="Total Requests"
          value={loading ? "..." : stats.totalRequests.toLocaleString()}
          description="All-time gateway requests"
        />
        <StatCard
          title="Masked Items"
          value={loading ? "..." : stats.maskedItems.toLocaleString()}
          description="PII items masked by the gateway"
        />
        <StatCard
          title="Policy Blocks"
          value={loading ? "..." : stats.policyBlocks.toLocaleString()}
          description="Requests blocked by policy"
        />
        <StatCard
          title="Active Sessions"
          value={loading ? "..." : stats.activeSessions.toLocaleString()}
          description="Currently active sessions"
        />
      </div>

      {/* Recent Activity */}
      <div className="mt-8">
        <h2 className="text-lg font-semibold">Recent Activity</h2>
        <div className="mt-4 overflow-x-auto rounded-lg border border-gray-200 bg-white shadow-sm">
          <table className="min-w-full divide-y divide-gray-200 text-sm">
            <thead className="bg-gray-50">
              <tr>
                <th className="px-4 py-3 text-left font-medium text-gray-500">
                  Timestamp
                </th>
                <th className="px-4 py-3 text-left font-medium text-gray-500">
                  Action
                </th>
                <th className="px-4 py-3 text-left font-medium text-gray-500">
                  User
                </th>
                <th className="px-4 py-3 text-left font-medium text-gray-500">
                  Status
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {placeholderActivity.map((row) => (
                <tr key={row.id} className="hover:bg-gray-50">
                  <td className="whitespace-nowrap px-4 py-3 font-mono text-gray-600">
                    {row.timestamp}
                  </td>
                  <td className="px-4 py-3">{row.action}</td>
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
