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

  const [newName, setNewName] = useState("");
  const [newDescription, setNewDescription] = useState("");
  const [newRego, setNewRego] = useState("package fusion.policy\n\ndefault allow = true\n");

  useEffect(() => {
    getPolicies()
      .then(setPolicies)
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  const handleCreate = async () => {
    if (!newName.trim()) return;
    try {
      const p = await createPolicy({ name: newName, description: newDescription, enabled: true, rego: newRego, rules: [] });
      setPolicies((prev) => [...prev, p]);
      setShowCreate(false);
      setNewName("");
      setNewDescription("");
      setNewRego("package fusion.policy\n\ndefault allow = true\n");
    } catch { /* */ }
  };

  const handleToggle = async (policy: Policy) => {
    try {
      const updated = await updatePolicy(policy.id, { enabled: !policy.enabled });
      setPolicies((prev) => prev.map((p) => (p.id === updated.id ? updated : p)));
      if (selectedPolicy?.id === updated.id) setSelectedPolicy(updated);
    } catch { /* */ }
  };

  const handleDelete = async (id: string) => {
    try {
      await deletePolicy(id);
      setPolicies((prev) => prev.filter((p) => p.id !== id));
      if (selectedPolicy?.id === id) setSelectedPolicy(null);
    } catch { /* */ }
  };

  const handleSaveRego = async () => {
    if (!selectedPolicy) return;
    try {
      const updated = await updatePolicy(selectedPolicy.id, { rego: selectedPolicy.rego });
      setPolicies((prev) => prev.map((p) => (p.id === updated.id ? updated : p)));
      setEditing(false);
    } catch { /* */ }
  };

  return (
    <div>
      <div className="flex items-start justify-between mb-8">
        <div>
          <h1 className="font-heading text-xl font-bold text-text-primary">Policy Manager</h1>
          <p className="mt-1 text-sm text-text-muted">Manage OPA/Rego policies for the AI gateway</p>
        </div>
        <button className="btn-primary text-xs" onClick={() => setShowCreate(true)}>New Policy</button>
      </div>

      {/* Create form */}
      {showCreate && (
        <div className="card mb-6">
          <div className="flex items-center justify-between mb-4">
            <h3 className="font-heading text-sm font-semibold text-text-primary">Create Policy</h3>
            <button className="btn-ghost text-xs" onClick={() => setShowCreate(false)}>Cancel</button>
          </div>
          <div className="space-y-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-text-faint">Policy Name</label>
              <input className="input w-full" placeholder="e.g. Confidential Data Guard" value={newName} onChange={(e) => setNewName(e.target.value)} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-text-faint">Description</label>
              <input className="input w-full" placeholder="What does this policy enforce?" value={newDescription} onChange={(e) => setNewDescription(e.target.value)} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-text-faint">Rego Policy</label>
              <textarea
                className="input w-full resize-none font-mono text-xs"
                rows={8}
                value={newRego}
                onChange={(e) => setNewRego(e.target.value)}
                spellCheck={false}
              />
            </div>
            <div className="flex gap-2 pt-1">
              <button className="btn-primary text-xs" onClick={handleCreate} disabled={!newName.trim()}>Create Policy</button>
              <button className="btn-secondary text-xs" onClick={() => setShowCreate(false)}>Cancel</button>
            </div>
          </div>
        </div>
      )}

      {/* Two-column layout */}
      <div className="grid grid-cols-1 gap-card-gap lg:grid-cols-3">
        {/* Policy list */}
        <div className="lg:col-span-1">
          <p className="text-xs text-text-faint mb-3">
            {policies.length} {policies.length === 1 ? "policy" : "policies"}
          </p>

          {loading && (
            <div className="flex items-center gap-2 py-8">
              <div className="spinner" />
              <span className="text-xs text-text-faint">Loading policies</span>
            </div>
          )}

          {!loading && policies.length === 0 && (
            <div className="rounded-card border border-dashed border-border py-12 text-center">
              <p className="text-sm text-text-muted">No policies yet</p>
              <p className="mt-1 text-xs text-text-faint">Create your first policy</p>
            </div>
          )}

          <div className="space-y-2">
            {policies.map((p) => (
              <button
                key={p.id}
                className={`w-full cursor-pointer rounded-card border p-3 text-left transition-colors ${
                  selectedPolicy?.id === p.id
                    ? "border-accent/30 bg-bg-card"
                    : "border-border bg-bg-card hover:border-border-hover"
                }`}
                onClick={() => { setSelectedPolicy(p); setEditing(false); }}
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <div className={`dot ${p.enabled ? "dot-ok" : "dot-idle"}`} />
                    <span className="text-sm font-medium text-text-primary truncate">{p.name}</span>
                  </div>
                  <span className={`text-[10px] font-medium ${p.enabled ? "text-success" : "text-text-faint"}`}>
                    {p.enabled ? "Active" : "Disabled"}
                  </span>
                </div>
                {p.description && (
                  <p className="mt-1 truncate text-xs text-text-faint pl-4">{p.description}</p>
                )}
              </button>
            ))}
          </div>
        </div>

        {/* Policy detail */}
        <div className="lg:col-span-2">
          {selectedPolicy ? (
            <div className="card">
              <div className="flex items-start justify-between mb-4">
                <div>
                  <div className="flex items-center gap-2">
                    <h3 className="font-heading text-sm font-semibold text-text-primary">{selectedPolicy.name}</h3>
                    <span className={`text-[10px] font-medium ${selectedPolicy.enabled ? "text-success" : "text-text-faint"}`}>
                      {selectedPolicy.enabled ? "Active" : "Disabled"}
                    </span>
                  </div>
                  {selectedPolicy.description && (
                    <p className="mt-1 text-xs text-text-muted">{selectedPolicy.description}</p>
                  )}
                  <p className="mt-1 text-[10px] text-text-faint">
                    Updated {new Date(selectedPolicy.updatedAt).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" })}
                  </p>
                </div>
                <div className="flex gap-2">
                  <button className="btn-secondary text-xs" onClick={() => handleToggle(selectedPolicy)}>
                    {selectedPolicy.enabled ? "Disable" : "Enable"}
                  </button>
                  <button className="btn-danger text-xs" onClick={() => handleDelete(selectedPolicy.id)}>Delete</button>
                </div>
              </div>

              <div className="border-t border-border pt-4">
                <div className="flex items-center justify-between mb-3">
                  <span className="text-xs font-medium text-text-muted">Rego Policy</span>
                  {!editing ? (
                    <button className="btn-ghost text-xs" onClick={() => setEditing(true)}>Edit</button>
                  ) : (
                    <div className="flex gap-2">
                      <button className="btn-primary text-xs" onClick={handleSaveRego}>Save</button>
                      <button className="btn-secondary text-xs" onClick={() => setEditing(false)}>Cancel</button>
                    </div>
                  )}
                </div>

                <div className="rounded-card border border-border bg-bg overflow-hidden">
                  <div className="flex items-center justify-between border-b border-border px-3 py-2">
                    <span className="font-mono text-[10px] text-text-faint">policy.rego</span>
                    <span className="text-[10px] font-medium text-accent">OPA Rego</span>
                  </div>
                  {editing ? (
                    <textarea
                      className="w-full resize-none bg-transparent p-4 font-mono text-xs leading-relaxed text-text-secondary outline-none"
                      rows={20}
                      value={selectedPolicy.rego}
                      onChange={(e) => setSelectedPolicy({ ...selectedPolicy, rego: e.target.value })}
                      spellCheck={false}
                    />
                  ) : (
                    <pre className="max-h-[480px] overflow-auto p-4 font-mono text-xs leading-relaxed text-text-secondary">
                      {selectedPolicy.rego || <span className="italic text-text-faint">No Rego policy defined</span>}
                    </pre>
                  )}
                </div>
              </div>
            </div>
          ) : (
            <div className="flex h-full min-h-[320px] flex-col items-center justify-center rounded-card border border-dashed border-border text-center">
              <p className="text-sm text-text-muted">No policy selected</p>
              <p className="mt-1 text-xs text-text-faint">Choose a policy from the list</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
