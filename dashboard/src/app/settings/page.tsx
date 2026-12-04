"use client";

import { useEffect, useState } from "react";
import { getHealth, getAgentHealth } from "@/lib/api";
import type { HealthResponse, AgentHealthResponse } from "@/lib/api";

type Tab = "connections" | "api-keys" | "system";

interface ApiKeyEntry {
  id: string;
  name: string;
  prefix: string;
  created: string;
  lastUsed: string;
}

export default function SettingsPage() {
  const [tab, setTab] = useState<Tab>("connections");
  const [gatewayHealth, setGatewayHealth] = useState<HealthResponse | null>(null);
  const [agentHealth, setAgentHealth] = useState<AgentHealthResponse | null>(null);

  const [apiKeys] = useState<ApiKeyEntry[]>([
    { id: "1", name: "Dashboard", prefix: "afp_dash_", created: "2026-01-15", lastUsed: "2026-02-24" },
    { id: "2", name: "CI/CD Pipeline", prefix: "afp_cicd_", created: "2026-02-01", lastUsed: "2026-02-23" },
  ]);

  useEffect(() => {
    getHealth().then(setGatewayHealth).catch(() => {});
    getAgentHealth().then(setAgentHealth).catch(() => {});
  }, []);

  const tabs: { key: Tab; label: string }[] = [
    { key: "connections", label: "Fusion Connections" },
    { key: "api-keys", label: "API Keys" },
    { key: "system", label: "System" },
  ];

  return (
    <div>
      <div className="mb-8">
        <h1 className="font-heading text-xl font-bold text-text-primary">Settings</h1>
        <p className="mt-1 text-sm text-text-muted">Manage connections, API keys, and system configuration</p>
      </div>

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

      {/* Connections */}
      {tab === "connections" && (
        <div className="card max-w-2xl">
          <h3 className="font-heading text-sm font-semibold text-text-primary mb-2">
            Per-Session Fusion Credentials
          </h3>
          <p className="text-sm text-text-muted leading-relaxed">
            Fusion credentials are entered per-session in the Agent Workspace.
            Click &quot;Connect Fusion&quot; in the workspace header to connect.
          </p>
          <div className="mt-4 rounded-card border border-border bg-bg p-4">
            <p className="text-xs font-medium text-text-secondary mb-1">Zero-persistence credential handling</p>
            <p className="text-xs text-text-muted leading-relaxed">
              Credentials are sent with each request and discarded immediately.
              Never stored on the server, in the database, or in browser storage.
            </p>
          </div>
          <p className="mt-4 text-xs text-text-faint">
            Default Fusion base URL can be configured via{" "}
            <code className="font-mono text-text-muted bg-bg px-1 py-0.5 rounded border border-border text-[11px]">
              AGENT_FUSION_BASE_URL
            </code>{" "}
            environment variable.
          </p>
        </div>
      )}

      {/* API Keys */}
      {tab === "api-keys" && (
        <div>
          <div className="mb-4 flex items-center justify-between">
            <p className="text-sm text-text-muted">API keys for gateway and agent service authentication</p>
            <button className="btn-primary text-xs">Generate Key</button>
          </div>
          <div className="rounded-card border border-border overflow-x-auto">
            <table className="min-w-full text-sm">
              <thead>
                <tr className="border-b border-border">
                  <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-text-faint">Name</th>
                  <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-text-faint">Key Prefix</th>
                  <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-text-faint">Created</th>
                  <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-text-faint">Last Used</th>
                  <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-text-faint">Actions</th>
                </tr>
              </thead>
              <tbody>
                {apiKeys.map((k) => (
                  <tr key={k.id} className="border-b border-border last:border-b-0">
                    <td className="px-4 py-3 text-sm font-medium text-text-primary">{k.name}</td>
                    <td className="px-4 py-3">
                      <code className="font-mono text-xs text-text-muted bg-bg px-1.5 py-0.5 rounded border border-border">{k.prefix}****</code>
                    </td>
                    <td className="px-4 py-3 text-xs text-text-faint">{k.created}</td>
                    <td className="px-4 py-3 text-xs text-text-faint">{k.lastUsed}</td>
                    <td className="px-4 py-3"><button className="btn-danger text-xs">Revoke</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="mt-3 text-xs text-text-faint">Keys are shown once at creation. Store them securely.</p>
        </div>
      )}

      {/* System */}
      {tab === "system" && (
        <div className="grid grid-cols-1 gap-card-gap lg:grid-cols-2">
          {/* Gateway */}
          <div className="card">
            <div className="flex items-center justify-between mb-4">
              <h3 className="font-heading text-sm font-semibold text-text-primary">Gateway Service</h3>
              {gatewayHealth && (
                <div className="flex items-center gap-1.5">
                  <div className="dot dot-ok" />
                  <span className="text-xs text-text-faint">Live</span>
                </div>
              )}
            </div>
            {gatewayHealth ? (
              <div className="space-y-2">
                {[
                  { label: "Status", value: gatewayHealth.status },
                  { label: "Version", value: gatewayHealth.version ?? "N/A" },
                  { label: "Uptime", value: gatewayHealth.uptime ?? "N/A" },
                ].map((row) => (
                  <div key={row.label} className="flex items-center justify-between rounded-card bg-bg px-3 py-2 border border-border">
                    <span className="text-xs text-text-faint">{row.label}</span>
                    <span className="text-xs text-text-secondary font-mono">{row.value}</span>
                  </div>
                ))}
              </div>
            ) : (
              <div className="flex items-center gap-2 rounded-card bg-bg px-3 py-3 border border-border">
                <div className="dot dot-err" />
                <span className="text-xs text-text-faint">Unable to reach gateway</span>
              </div>
            )}
          </div>

          {/* Agent Service */}
          <div className="card">
            <div className="flex items-center justify-between mb-4">
              <h3 className="font-heading text-sm font-semibold text-text-primary">Agent Service</h3>
              {agentHealth && (
                <div className="flex items-center gap-1.5">
                  <div className="dot dot-ok" />
                  <span className="text-xs text-text-faint">Live</span>
                </div>
              )}
            </div>
            {agentHealth ? (
              <div className="space-y-2">
                {[
                  { label: "Status", value: agentHealth.status },
                  { label: "Agents", value: agentHealth.agents?.join(", ") ?? "N/A" },
                  { label: "Gateway URL", value: agentHealth.gateway_url },
                ].map((row) => (
                  <div key={row.label} className="flex items-center justify-between rounded-card bg-bg px-3 py-2 border border-border">
                    <span className="text-xs text-text-faint">{row.label}</span>
                    <span className="text-xs text-text-secondary font-mono">{row.value}</span>
                  </div>
                ))}
              </div>
            ) : (
              <div className="flex items-center gap-2 rounded-card bg-bg px-3 py-3 border border-border">
                <div className="dot dot-err" />
                <span className="text-xs text-text-faint">Unable to reach agent service</span>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
