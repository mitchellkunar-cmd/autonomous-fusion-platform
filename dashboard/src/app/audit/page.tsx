"use client";

import { useCallback, useEffect, useState } from "react";
import { getAuditLogs } from "@/lib/api";
import type { AuditLogEntry } from "@/lib/api";

export default function AuditTrailPage() {
  const [entries, setEntries] = useState<AuditLogEntry[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [pageSize] = useState(25);
  const [loading, setLoading] = useState(true);

  // Filters
  const [userFilter, setUserFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [expandedId, setExpandedId] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await getAuditLogs({
        page,
        pageSize,
        user: userFilter || undefined,
        status: statusFilter || undefined,
      });
      setEntries(res.entries ?? []);
      setTotal(res.total ?? 0);
    } catch {
      // Keep existing data on error
    } finally {
      setLoading(false);
    }
  }, [page, pageSize, userFilter, statusFilter]);

  useEffect(() => {
    load();
  }, [load]);

  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  const exportCsv = () => {
    const header = "id,timestamp,action,user,resource,status\n";
    const rows = entries
      .map(
        (e) =>
          `${e.id},${e.timestamp},${e.action},${e.user},${e.resource},${e.status}`
      )
      .join("\n");
    const blob = new Blob([header + rows], { type: "text/csv" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "audit-trail.csv";
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div>
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">Audit Trail</h1>
          <p className="mt-1 text-sm text-gray-400">
            Gateway request and response audit log
          </p>
        </div>
        <button className="btn-secondary text-xs" onClick={exportCsv}>
          Export CSV
        </button>
      </div>

      {/* Filters */}
      <div className="mt-6 flex flex-wrap gap-3">
        <input
          type="text"
          className="input w-48 text-xs"
          placeholder="Filter by user..."
          value={userFilter}
          onChange={(e) => {
            setUserFilter(e.target.value);
            setPage(1);
          }}
        />
        <select
          className="input text-xs"
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value);
            setPage(1);
          }}
        >
          <option value="">All statuses</option>
          <option value="allowed">Allowed</option>
          <option value="masked">Masked</option>
          <option value="blocked">Blocked</option>
        </select>
        <button className="btn-secondary text-xs" onClick={load}>
          Refresh
        </button>
      </div>

      {/* Table */}
      <div className="mt-4 overflow-x-auto rounded-lg border border-gray-800">
        <table className="min-w-full divide-y divide-gray-800 text-sm">
          <thead className="bg-gray-900">
            <tr>
              <th className="px-4 py-3 text-left text-gray-400">Timestamp</th>
              <th className="px-4 py-3 text-left text-gray-400">Action</th>
              <th className="px-4 py-3 text-left text-gray-400">User</th>
              <th className="px-4 py-3 text-left text-gray-400">Resource</th>
              <th className="px-4 py-3 text-left text-gray-400">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-800/50">
            {loading && entries.length === 0 && (
              <tr>
                <td
                  colSpan={5}
                  className="px-4 py-8 text-center text-gray-500"
                >
                  Loading...
                </td>
              </tr>
            )}
            {!loading && entries.length === 0 && (
              <tr>
                <td
                  colSpan={5}
                  className="px-4 py-8 text-center text-gray-500"
                >
                  No audit entries found.
                </td>
              </tr>
            )}
            {entries.map((e) => (
              <>
                <tr
                  key={e.id}
                  className="cursor-pointer hover:bg-gray-900/50"
                  onClick={() =>
                    setExpandedId(expandedId === e.id ? null : e.id)
                  }
                >
                  <td className="whitespace-nowrap px-4 py-3 font-mono text-xs text-gray-500">
                    {e.timestamp}
                  </td>
                  <td className="px-4 py-3 text-gray-300">{e.action}</td>
                  <td className="px-4 py-3 text-gray-500">{e.user}</td>
                  <td className="px-4 py-3 text-xs text-gray-500">
                    {e.resource}
                  </td>
                  <td className="px-4 py-3">
                    <span
                      className={
                        e.status === "allowed"
                          ? "badge-green"
                          : e.status === "blocked"
                            ? "badge-red"
                            : "badge-yellow"
                      }
                    >
                      {e.status}
                    </span>
                  </td>
                </tr>
                {expandedId === e.id && (
                  <tr key={`${e.id}-details`}>
                    <td
                      colSpan={5}
                      className="bg-gray-900 px-6 py-3"
                    >
                      <pre className="max-h-48 overflow-auto rounded bg-gray-800 p-3 text-xs text-gray-400">
                        {JSON.stringify(e.details, null, 2)}
                      </pre>
                    </td>
                  </tr>
                )}
              </>
            ))}
          </tbody>
        </table>
      </div>

      {/* Pagination */}
      <div className="mt-4 flex items-center justify-between">
        <p className="text-xs text-gray-500">
          Showing {entries.length} of {total} entries
        </p>
        <div className="flex gap-2">
          <button
            className="btn-secondary text-xs"
            disabled={page <= 1}
            onClick={() => setPage((p) => p - 1)}
          >
            Previous
          </button>
          <span className="flex items-center text-xs text-gray-500">
            Page {page} of {totalPages}
          </span>
          <button
            className="btn-secondary text-xs"
            disabled={page >= totalPages}
            onClick={() => setPage((p) => p + 1)}
          >
            Next
          </button>
        </div>
      </div>
    </div>
  );
}
