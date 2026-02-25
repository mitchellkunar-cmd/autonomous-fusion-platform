"use client";

import { useEffect, useState } from "react";
import { getHealth, getAgentHealth } from "@/lib/api";
import type { HealthResponse, AgentHealthResponse } from "@/lib/api";

type Tab = "connections" | "api-keys" | "system";

interface ConnectionProfile {
  id: string;
  name: string;
  base_url: string;
  username: string;
  status: "connected" | "disconnected" | "unknown";
}

interface ApiKeyEntry {
  id: string;
  name: string;
  prefix: string;
  created: string;
  lastUsed: string;
}

export default function SettingsPage() {
  const [tab, setTab] = useState<Tab>("connections");
  const [gatewayHealth, setGatewayHealth] = useState<HealthResponse | null>(
    null
  );
  const [agentHealth, setAgentHealth] =
    useState<AgentHealthResponse | null>(null);

  // Placeholder data
  const [connections] = useState<ConnectionProfile[]>([
    {
      id: "1",
      name: "Production",
      base_url: "https://fa-xxxx.oraclecloud.com",
      username: "fusion_admin",
      status: "connected",
    },
    {
      id: "2",
      name: "Sandbox",
      base_url: "https://fa-test.oraclecloud.com",
      username: "test_admin",
      status: "disconnected",
    },
  ]);

  const [apiKeys] = useState<ApiKeyEntry[]>([
    {
      id: "1",
      name: "Dashboard",
      prefix: "afp_dash_",
      created: "2026-01-15",
      lastUsed: "2026-02-24",
    },
    {
      id: "2",
      name: "CI/CD Pipeline",
      prefix: "afp_cicd_",
      created: "2026-02-01",
      lastUsed: "2026-02-23",
    },
  ]);

  const [showAddConnection, setShowAddConnection] = useState(false);
  const [newConn, setNewConn] = useState({
    name: "",
    base_url: "",
    username: "",
    password: "",
  });

  useEffect(() => {
    getHealth().then(setGatewayHealth).catch(() => {});
    getAgentHealth().then(setAgentHealth).catch(() => {});
  }, []);

  const tabClass = (t: Tab) =>
    `px-4 py-2 text-sm font-medium border-b-2 transition-colors ${
      tab === t
        ? "border-indigo-500 text-indigo-400"
        : "border-transparent text-gray-500 hover:text-gray-300"
    }`;

  return (
    <div>
      <h1 className="text-2xl font-bold text-white">Settings</h1>
      <p className="mt-1 text-sm text-gray-400">
        Manage connections, API keys, and system configuration
      </p>

      {/* Tabs */}
      <div className="mt-6 flex border-b border-gray-800">
        <button
          className={tabClass("connections")}
          onClick={() => setTab("connections")}
        >
          Fusion Connections
        </button>
        <button
          className={tabClass("api-keys")}
          onClick={() => setTab("api-keys")}
        >
          API Keys
        </button>
        <button
          className={tabClass("system")}
          onClick={() => setTab("system")}
        >
          System
        </button>
      </div>

      {/* Connections Tab */}
      {tab === "connections" && (
        <div className="mt-6">
          <div className="flex items-center justify-between">
            <p className="text-sm text-gray-400">
              Oracle Fusion Cloud connection profiles
            </p>
            <button
              className="btn-primary text-xs"
              onClick={() => setShowAddConnection(true)}
            >
              Add Connection
            </button>
          </div>

          {showAddConnection && (
            <div className="card mt-4">
              <h3 className="card-header">New Connection</h3>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <input
                  className="input"
                  placeholder="Connection name"
                  value={newConn.name}
                  onChange={(e) =>
                    setNewConn({ ...newConn, name: e.target.value })
                  }
                />
                <input
                  className="input"
                  placeholder="Base URL (e.g. https://fa-xxxx.oraclecloud.com)"
                  value={newConn.base_url}
                  onChange={(e) =>
                    setNewConn({ ...newConn, base_url: e.target.value })
                  }
                />
                <input
                  className="input"
                  placeholder="Username"
                  value={newConn.username}
                  onChange={(e) =>
                    setNewConn({ ...newConn, username: e.target.value })
                  }
                />
                <input
                  className="input"
                  type="password"
                  placeholder="Password"
                  value={newConn.password}
                  onChange={(e) =>
                    setNewConn({ ...newConn, password: e.target.value })
                  }
                />
              </div>
              <div className="mt-4 flex gap-2">
                <button className="btn-primary text-xs">Test & Save</button>
                <button
                  className="btn-secondary text-xs"
                  onClick={() => setShowAddConnection(false)}
                >
                  Cancel
                </button>
              </div>
            </div>
          )}

          <div className="mt-4 space-y-3">
            {connections.map((c) => (
              <div
                key={c.id}
                className="flex items-center justify-between rounded-lg border border-gray-800 bg-gray-900 p-4"
              >
                <div>
                  <p className="text-sm font-medium text-white">{c.name}</p>
                  <p className="text-xs text-gray-500">
                    {c.base_url} &middot; {c.username}
                  </p>
                </div>
                <div className="flex items-center gap-3">
                  <span
                    className={
                      c.status === "connected" ? "badge-green" : "badge-red"
                    }
                  >
                    {c.status}
                  </span>
                  <button className="text-xs text-gray-500 hover:text-gray-300">
                    Edit
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* API Keys Tab */}
      {tab === "api-keys" && (
        <div className="mt-6">
          <div className="flex items-center justify-between">
            <p className="text-sm text-gray-400">
              API keys for gateway and agent service authentication
            </p>
            <button className="btn-primary text-xs">Generate Key</button>
          </div>

          <div className="mt-4 overflow-x-auto rounded-lg border border-gray-800">
            <table className="min-w-full divide-y divide-gray-800 text-sm">
              <thead className="bg-gray-900">
                <tr>
                  <th className="px-4 py-3 text-left text-gray-400">Name</th>
                  <th className="px-4 py-3 text-left text-gray-400">Prefix</th>
                  <th className="px-4 py-3 text-left text-gray-400">
                    Created
                  </th>
                  <th className="px-4 py-3 text-left text-gray-400">
                    Last Used
                  </th>
                  <th className="px-4 py-3 text-left text-gray-400">
                    Actions
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-800/50">
                {apiKeys.map((k) => (
                  <tr key={k.id} className="hover:bg-gray-900/50">
                    <td className="px-4 py-3 text-gray-300">{k.name}</td>
                    <td className="px-4 py-3 font-mono text-xs text-gray-500">
                      {k.prefix}****
                    </td>
                    <td className="px-4 py-3 text-xs text-gray-500">
                      {k.created}
                    </td>
                    <td className="px-4 py-3 text-xs text-gray-500">
                      {k.lastUsed}
                    </td>
                    <td className="px-4 py-3">
                      <button className="text-xs text-red-400 hover:text-red-300">
                        Revoke
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* System Tab */}
      {tab === "system" && (
        <div className="mt-6 grid grid-cols-1 gap-4 lg:grid-cols-2">
          <div className="card">
            <h3 className="card-header">Gateway Service</h3>
            {gatewayHealth ? (
              <div className="space-y-2 text-sm">
                <div className="flex justify-between">
                  <span className="text-gray-400">Status</span>
                  <span className="badge-green">{gatewayHealth.status}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-400">Version</span>
                  <span className="text-gray-300">
                    {gatewayHealth.version ?? "N/A"}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-400">Uptime</span>
                  <span className="text-gray-300">
                    {gatewayHealth.uptime ?? "N/A"}
                  </span>
                </div>
              </div>
            ) : (
              <p className="text-sm text-gray-500">
                Unable to reach gateway service
              </p>
            )}
          </div>
          <div className="card">
            <h3 className="card-header">Agent Service</h3>
            {agentHealth ? (
              <div className="space-y-2 text-sm">
                <div className="flex justify-between">
                  <span className="text-gray-400">Status</span>
                  <span className="badge-green">{agentHealth.status}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-400">Agents</span>
                  <span className="text-gray-300">
                    {agentHealth.agents?.join(", ") ?? "N/A"}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-400">Gateway URL</span>
                  <span className="font-mono text-xs text-gray-300">
                    {agentHealth.gateway_url}
                  </span>
                </div>
              </div>
            ) : (
              <p className="text-sm text-gray-500">
                Unable to reach agent service
              </p>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
