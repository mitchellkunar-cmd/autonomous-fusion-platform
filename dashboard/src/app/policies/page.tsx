"use client";

import { useEffect, useState } from "react";
import { getPolicies, createPolicy, updatePolicy, deletePolicy } from "@/lib/api";
import type { Policy } from "@/lib/api";

export default function PolicyManagerPage() {
  const [policies, setPolicies] = useState<Policy[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedPolicy, setSelectedPolicy] = useState<Policy | null>(null);
  const [editing, setEditing] = useState(false);
  const [showCreate, setShowCreate] = useState(false);

  // Create form
  const [newName, setNewName] = useState("");
  const [newDescription, setNewDescription] = useState("");
  const [newRego, setNewRego] = useState(
    'package fusion.policy\n\ndefault allow = true\n'
  );

  useEffect(() => {
    getPolicies()
      .then(setPolicies)
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  const handleCreate = async () => {
    if (!newName.trim()) return;
    try {
      const p = await createPolicy({
        name: newName,
        description: newDescription,
        enabled: true,
        rego: newRego,
        rules: [],
      });
      setPolicies((prev) => [...prev, p]);
      setShowCreate(false);
      setNewName("");
      setNewDescription("");
      setNewRego('package fusion.policy\n\ndefault allow = true\n');
    } catch {
      // Handle error silently
    }
  };

  const handleToggle = async (policy: Policy) => {
    try {
      const updated = await updatePolicy(policy.id, {
        enabled: !policy.enabled,
      });
      setPolicies((prev) =>
        prev.map((p) => (p.id === updated.id ? updated : p))
      );
    } catch {
      // Handle error silently
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await deletePolicy(id);
      setPolicies((prev) => prev.filter((p) => p.id !== id));
      if (selectedPolicy?.id === id) setSelectedPolicy(null);
    } catch {
      // Handle error silently
    }
  };

  const handleSaveRego = async () => {
    if (!selectedPolicy) return;
    try {
      const updated = await updatePolicy(selectedPolicy.id, {
        rego: selectedPolicy.rego,
      });
      setPolicies((prev) =>
        prev.map((p) => (p.id === updated.id ? updated : p))
      );
      setEditing(false);
    } catch {
      // Handle error silently
    }
  };

  return (
    <div>
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">Policy Manager</h1>
          <p className="mt-1 text-sm text-gray-400">
            Manage OPA/Rego policies for the AI gateway
          </p>
        </div>
        <button className="btn-primary" onClick={() => setShowCreate(true)}>
          New Policy
        </button>
      </div>

      {/* Create Dialog */}
      {showCreate && (
        <div className="card mt-6">
          <h3 className="card-header">Create Policy</h3>
          <div className="space-y-3">
            <input
              className="input w-full"
              placeholder="Policy name"
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
            />
            <input
              className="input w-full"
              placeholder="Description"
              value={newDescription}
              onChange={(e) => setNewDescription(e.target.value)}
            />
            <textarea
              className="input w-full font-mono text-xs"
              rows={8}
              value={newRego}
              onChange={(e) => setNewRego(e.target.value)}
            />
            <div className="flex gap-2">
              <button className="btn-primary text-xs" onClick={handleCreate}>
                Create
              </button>
              <button
                className="btn-secondary text-xs"
                onClick={() => setShowCreate(false)}
              >
                Cancel
              </button>
            </div>
          </div>
        </div>
      )}

      <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Policy List */}
        <div className="lg:col-span-1">
          {loading && (
            <p className="text-sm text-gray-500">Loading policies...</p>
          )}
          <div className="space-y-2">
            {policies.map((p) => (
              <div
                key={p.id}
                className={`cursor-pointer rounded-lg border p-3 transition-colors ${
                  selectedPolicy?.id === p.id
                    ? "border-indigo-600 bg-gray-900"
                    : "border-gray-800 bg-gray-900 hover:border-gray-700"
                }`}
                onClick={() => {
                  setSelectedPolicy(p);
                  setEditing(false);
                }}
              >
                <div className="flex items-center justify-between">
                  <span className="text-sm font-medium text-white">
                    {p.name}
                  </span>
                  <span
                    className={p.enabled ? "badge-green" : "badge-gray"}
                  >
                    {p.enabled ? "Active" : "Disabled"}
                  </span>
                </div>
                <p className="mt-1 text-xs text-gray-500">{p.description}</p>
              </div>
            ))}
          </div>
        </div>

        {/* Policy Detail / Rego Editor */}
        <div className="lg:col-span-2">
          {selectedPolicy ? (
            <div className="card">
              <div className="flex items-center justify-between">
                <h3 className="card-header">{selectedPolicy.name}</h3>
                <div className="flex gap-2">
                  <button
                    className="btn-secondary text-xs"
                    onClick={() => handleToggle(selectedPolicy)}
                  >
                    {selectedPolicy.enabled ? "Disable" : "Enable"}
                  </button>
                  <button
                    className="text-xs text-red-400 hover:text-red-300"
                    onClick={() => handleDelete(selectedPolicy.id)}
                  >
                    Delete
                  </button>
                </div>
              </div>
              <p className="text-sm text-gray-400">
                {selectedPolicy.description}
              </p>
              <p className="mt-2 text-xs text-gray-500">
                Updated: {new Date(selectedPolicy.updatedAt).toLocaleString()}
              </p>

              <div className="mt-4">
                <div className="flex items-center justify-between">
                  <p className="text-sm font-medium text-gray-300">
                    Rego Policy
                  </p>
                  {!editing ? (
                    <button
                      className="btn-secondary text-xs"
                      onClick={() => setEditing(true)}
                    >
                      Edit
                    </button>
                  ) : (
                    <div className="flex gap-2">
                      <button
                        className="btn-primary text-xs"
                        onClick={handleSaveRego}
                      >
                        Save
                      </button>
                      <button
                        className="btn-secondary text-xs"
                        onClick={() => setEditing(false)}
                      >
                        Cancel
                      </button>
                    </div>
                  )}
                </div>
                {editing ? (
                  <textarea
                    className="input mt-2 w-full font-mono text-xs"
                    rows={16}
                    value={selectedPolicy.rego}
                    onChange={(e) =>
                      setSelectedPolicy({
                        ...selectedPolicy,
                        rego: e.target.value,
                      })
                    }
                  />
                ) : (
                  <pre className="mt-2 max-h-96 overflow-auto rounded bg-gray-800 p-4 text-xs text-gray-300">
                    {selectedPolicy.rego || "No Rego policy defined"}
                  </pre>
                )}
              </div>
            </div>
          ) : (
            <div className="flex h-64 items-center justify-center rounded-lg border border-gray-800">
              <p className="text-sm text-gray-500">
                Select a policy to view details
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
