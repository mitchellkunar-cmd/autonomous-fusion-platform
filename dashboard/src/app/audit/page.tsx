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
  const [userFilter, setUserFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [isLive, setIsLive] = useState(false);
  const [newIds, setNewIds] = useState<Set<string>>(new Set());

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await getAuditLogs({ page, per_page: pageSize });
      let data = res.data ?? [];
      if (userFilter) data = data.filter((e) => e.user_identifier?.toLowerCase().includes(userFilter.toLowerCase()));
      if (statusFilter) data = data.filter((e) => e.policy_result === statusFilter);

      // Highlight rows we haven't seen before during a Live session
      setEntries((prev) => {
        const prevIds = new Set(prev.map((p) => p.request_id));
        const fresh = new Set(data.filter((e) => !prevIds.has(e.request_id)).map((e) => e.request_id));
        if (fresh.size > 0) {
          setNewIds((existing) => {
            const merged = new Set(existing);
            fresh.forEach((id) => merged.add(id));
            return merged;
          });
          // Fade out the highlight after a couple seconds
          setTimeout(() => {
            setNewIds((existing) => {
              const remaining = new Set(existing);
              fresh.forEach((id) => remaining.delete(id));
              return remaining;
            });
          }, 2500);
        }
        return data;
      });

      setTotal(res.total ?? 0);
    } catch {
      /* keep existing */
    } finally {
      setLoading(false);
    }
  }, [page, pageSize, userFilter, statusFilter]);

  useEffect(() => { load(); }, [load]);

  // Live mode: poll every 2 seconds for new entries.
  useEffect(() => {
    if (!isLive) return;
    const interval = setInterval(() => { load(); }, 2000);
    return () => clearInterval(interval);
  }, [isLive, load]);

  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  const exportCsv = () => {
    const header = "request_id,timestamp,user,prompt,policy_result,tokens_in,tokens_out\n";
    const rows = entries.map((e) =>
      `${e.request_id},${e.timestamp},${e.user_identifier},"${(e.sanitized_prompt ?? "").replace(/"/g, '""')}",${e.policy_result},${e.tokens_input},${e.tokens_output}`
    ).join("\n");
    const blob = new Blob([header + rows], { type: "text/csv" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "audit-trail.csv";
    a.click();
    URL.revokeObjectURL(url);
  };

  const statusColor = (s: string) => {
    if (s === "allowed" || s === "passed") return "text-success";
    if (s === "blocked") return "text-danger";
    if (s === "masked") return "text-warning";
    return "text-text-muted";
  };

  return (
    <div>
      <div className="flex items-start justify-between mb-8">
        <div>
          <h1 className="font-heading text-xl font-bold text-text-primary">Audit Trail</h1>
          <p className="mt-1 text-sm text-text-muted">Gateway request and response audit log</p>
        </div>
        <div className="flex gap-2">
          <button className="btn-ghost text-xs" onClick={load}>Refresh</button>
          <button className="btn-secondary text-xs" onClick={exportCsv}>Export CSV</button>
        </div>
      </div>

      {/* Filters */}
      <div className="card mb-4">
        <div className="flex flex-wrap items-center gap-3">
          <input
            type="text"
            className="input text-xs w-52"
            placeholder="Filter by user..."
            value={userFilter}
            onChange={(e) => { setUserFilter(e.target.value); setPage(1); }}
          />
          <select
            className="input text-xs"
            value={statusFilter}
            onChange={(e) => { setStatusFilter(e.target.value); setPage(1); }}
          >
            <option value="">All statuses</option>
            <option value="allowed">Allowed</option>
            <option value="passed">Passed</option>
            <option value="masked">Masked</option>
            <option value="blocked">Blocked</option>
          </select>
          {(userFilter || statusFilter) && (
            <button className="text-xs text-text-faint hover:text-text-muted" onClick={() => { setUserFilter(""); setStatusFilter(""); setPage(1); }}>
              Clear filters
            </button>
          )}
          <span className="ml-auto text-xs text-text-faint">
            {loading ? "Loading..." : `${total.toLocaleString()} entries`}
          </span>
        </div>
      </div>

      {/* Table */}
      {loading && entries.length === 0 ? (
        <div className="card text-center py-8">
          <div className="flex items-center justify-center gap-2">
            <div className="spinner" />
            <span className="text-xs text-text-faint">Loading audit log</span>
          </div>
        </div>
      ) : entries.length === 0 ? (
        <div className="card text-center py-12">
          <p className="text-sm text-text-muted">No audit entries found</p>
          <p className="mt-1 text-xs text-text-faint">
            {userFilter || statusFilter ? "Try adjusting your filters" : "Entries appear as requests are processed"}
          </p>
        </div>
      ) : (
        <div className="rounded-card border border-border overflow-x-auto">
          <table className="min-w-full text-sm">
            <thead>
              <tr className="border-b border-border">
                <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-text-faint">Timestamp</th>
                <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-text-faint">Prompt</th>
                <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-text-faint">User</th>
                <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-text-faint">Tokens</th>
                <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-text-faint">Status</th>
              </tr>
            </thead>
            <tbody>
              {entries.map((e) => (
                <>
                  <tr
                    key={e.request_id}
                    className="border-b border-border cursor-pointer hover:bg-bg-elevated/30"
                    onClick={() => setExpandedId(expandedId === e.request_id ? null : e.request_id)}
                  >
                    <td className="whitespace-nowrap px-4 py-3 font-mono text-xs text-text-faint">
                      {new Date(e.timestamp).toLocaleString()}
                    </td>
                    <td className="px-4 py-3">
                      <p className="max-w-sm truncate text-xs text-text-secondary">
                        {e.sanitized_prompt?.slice(0, 80)}{(e.sanitized_prompt?.length ?? 0) > 80 ? "..." : ""}
                      </p>
                    </td>
                    <td className="px-4 py-3 text-xs text-text-muted">{e.user_identifier}</td>
                    <td className="px-4 py-3 text-xs text-text-faint">
                      {e.tokens_input?.toLocaleString()} / {e.tokens_output?.toLocaleString()}
                    </td>
                    <td className="px-4 py-3">
                      <span className={`text-xs font-medium ${statusColor(e.policy_result)}`}>{e.policy_result}</span>
                    </td>
                  </tr>
                  {expandedId === e.request_id && (
                    <tr key={`${e.request_id}-detail`}>
                      <td colSpan={5} className="bg-bg-card px-4 py-0">
                        <div className="border-l-2 border-accent py-4 pl-4">
                          <div className="grid grid-cols-2 gap-4">
                            <div>
                              <p className="text-[10px] font-semibold uppercase tracking-wider text-text-faint mb-2">Request Details</p>
                              <div className="space-y-1 text-xs">
                                <p><span className="text-text-faint">ID:</span> <span className="font-mono text-text-muted">{e.request_id}</span></p>
                                <p><span className="text-text-faint">Status Code:</span> <span className="text-text-muted">{e.status_code ?? "--"}</span></p>
                              </div>
                            </div>
                            <div>
                              <p className="text-[10px] font-semibold uppercase tracking-wider text-text-faint mb-2">Masking Actions</p>
                              {e.masking_actions && Array.isArray(e.masking_actions) && e.masking_actions.length > 0 ? (
                                <div className="space-y-1">
                                  {(e.masking_actions as Array<Record<string, unknown>>).map((a, i) => (
                                    <p key={i} className="text-xs text-text-muted">
                                      {String(a.pattern_type ?? a.type ?? "unknown")}: <span className="text-warning font-mono">{String(a.token ?? a.replacement ?? "masked")}</span>
                                    </p>
                                  ))}
                                </div>
                              ) : (
                                <p className="text-xs text-text-faint">No masking actions</p>
                              )}
                            </div>
                          </div>
                          {e.sanitized_prompt && e.sanitized_prompt.length > 80 && (
                            <div className="mt-3">
                              <p className="text-[10px] font-semibold uppercase tracking-wider text-text-faint mb-1">Full Prompt</p>
                              <div className="max-h-32 overflow-auto rounded-card bg-bg p-3 text-xs text-text-muted border border-border">
                                {e.sanitized_prompt}
                              </div>
                            </div>
                          )}
                        </div>
                      </td>
                    </tr>
                  )}
                </>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Pagination */}
      {!loading && entries.length > 0 && (
        <div className="mt-4 flex items-center justify-between">
          <p className="text-xs text-text-faint">
            Showing {entries.length} of {total.toLocaleString()} entries
          </p>
          <div className="flex items-center gap-1">
            <button className="btn-ghost text-xs" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>Previous</button>
            <span className="px-3 text-xs text-text-muted">Page {page} of {totalPages}</span>
            <button className="btn-ghost text-xs" disabled={page >= totalPages} onClick={() => setPage((p) => p + 1)}>Next</button>
          </div>
        </div>
      )}
    </div>
  );
}
