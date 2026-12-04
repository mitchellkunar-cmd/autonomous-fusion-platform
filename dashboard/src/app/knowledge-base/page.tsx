"use client";

import { useState } from "react";

interface ModuleEntry {
  name: string;
  display_name: string;
  subject_areas: number;
  description: string;
}

const modules: ModuleEntry[] = [
  { name: "financials", display_name: "Financials", subject_areas: 5, description: "AP Invoices, AP Payments, AR Transactions, GL Balances, FA Assets" },
  { name: "procurement", display_name: "Procurement", subject_areas: 4, description: "PO Headers, Requisitions, Negotiations, Suppliers" },
  { name: "hcm", display_name: "HCM", subject_areas: 5, description: "Workforce, Payroll, Absence, Talent, Recruiting" },
  { name: "scm", display_name: "SCM", subject_areas: 4, description: "Inventory, Sales Orders, Work Orders, Item Costing" },
  { name: "ppm", display_name: "PPM", subject_areas: 3, description: "Projects, Expenditures, Grants" },
  { name: "cx", display_name: "CX", subject_areas: 4, description: "Leads, Opportunities, Service Requests, Campaigns" },
];

const kbTypes = [
  { id: "otbi", label: "OTBI Modules", count: modules.length },
  { id: "fbdi", label: "FBDI Templates", count: 12 },
  { id: "setup", label: "Setup Tasks", count: 7 },
  { id: "tests", label: "Test Suites", count: 2 },
];

export default function KnowledgeBasePage() {
  const [selectedType, setSelectedType] = useState("otbi");
  const [searchQuery, setSearchQuery] = useState("");

  const filtered = modules.filter(
    (m) =>
      !searchQuery ||
      m.display_name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      m.description.toLowerCase().includes(searchQuery.toLowerCase())
  );

  return (
    <div>
      <div className="flex items-start justify-between mb-8">
        <div>
          <h1 className="font-heading text-xl font-bold text-text-primary">Knowledge Base</h1>
          <p className="mt-1 text-sm text-text-muted">Browse and manage Oracle Fusion knowledge modules</p>
        </div>
        <div className="flex gap-2">
          <button className="btn-secondary text-xs">Import</button>
          <button className="btn-secondary text-xs">Export</button>
        </div>
      </div>

      {/* Search + Type Tabs */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between mb-6">
        <div className="relative w-full max-w-sm">
          <input
            type="text"
            className="input w-full"
            placeholder="Search knowledge base..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
          />
          {searchQuery && (
            <button
              className="absolute inset-y-0 right-0 flex items-center pr-3 text-text-faint hover:text-text-muted"
              onClick={() => setSearchQuery("")}
            >
              x
            </button>
          )}
        </div>

        <div className="flex gap-1">
          {kbTypes.map((t) => (
            <button
              key={t.id}
              className={`rounded-btn px-3 py-1.5 text-xs font-medium transition-colors ${
                selectedType === t.id
                  ? "bg-accent text-white"
                  : "bg-bg-elevated text-text-muted hover:text-text-secondary"
              }`}
              onClick={() => setSelectedType(t.id)}
            >
              {t.label} ({t.count})
            </button>
          ))}
        </div>
      </div>

      {/* OTBI Modules */}
      {selectedType === "otbi" && (
        <div>
          {filtered.length === 0 ? (
            <div className="card text-center py-12">
              <p className="text-sm text-text-muted">No modules found</p>
              <p className="mt-1 text-xs text-text-faint">Try a different search term</p>
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-card-gap sm:grid-cols-2 lg:grid-cols-3">
              {filtered.map((m) => (
                <div key={m.name} className="card">
                  <div className="flex items-center justify-between mb-3">
                    <h3 className="text-sm font-semibold text-text-primary">{m.display_name}</h3>
                    <span className="text-xs text-accent font-medium">{m.subject_areas} SAs</span>
                  </div>
                  <p className="text-xs text-text-muted leading-relaxed">{m.description}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* FBDI */}
      {selectedType === "fbdi" && (
        <div className="card">
          <h3 className="font-heading text-sm font-semibold text-text-primary mb-2">FBDI Template Library</h3>
          <p className="text-sm text-text-muted mb-4">
            12 templates across AP, AR, GL, INV, and PO modules. Each includes sheet definitions, column mappings, and validation rules.
          </p>
          <div className="grid grid-cols-5 gap-3">
            {["AP", "AR", "GL", "INV", "PO"].map((mod) => (
              <div key={mod} className="flex flex-col items-center justify-center rounded-card border border-border bg-bg py-4">
                <span className="text-sm font-semibold text-text-primary">{mod}</span>
                <span className="mt-0.5 text-[10px] text-text-faint">Templates</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Setup Tasks */}
      {selectedType === "setup" && (
        <div className="card">
          <h3 className="font-heading text-sm font-semibold text-text-primary mb-2">Setup Task Definitions</h3>
          <p className="text-sm text-text-muted mb-4">
            7 module definitions with task IDs, FSM paths, dependencies, and REST API payloads.
          </p>
          <div className="rounded-card border border-border">
            <div className="grid grid-cols-2 divide-x divide-border">
              {[
                { label: "FSM Task IDs", desc: "Functional Setup Manager identifiers" },
                { label: "REST API Payloads", desc: "Pre-built JSON for endpoints" },
                { label: "Task Dependencies", desc: "Ordered execution graphs" },
                { label: "Validation Rules", desc: "Post-setup verification checks" },
              ].map((item) => (
                <div key={item.label} className="px-4 py-3">
                  <p className="text-xs font-medium text-text-secondary">{item.label}</p>
                  <p className="mt-0.5 text-xs text-text-faint">{item.desc}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Test Suites */}
      {selectedType === "tests" && (
        <div className="grid grid-cols-1 gap-card-gap sm:grid-cols-2">
          {[
            { name: "SCM Inventory Baseline", module: "scm_inventory", tests: 5, desc: "Endpoint accessibility tests for inventory APIs" },
            { name: "ERP Financials Baseline", module: "erp_financials", tests: 4, desc: "Endpoint accessibility tests for financial APIs" },
          ].map((s) => (
            <div key={s.name} className="card">
              <div className="flex items-center justify-between mb-2">
                <h3 className="text-sm font-semibold text-text-primary">{s.name}</h3>
                <span className="text-xs text-text-faint">{s.tests} tests</span>
              </div>
              <p className="text-xs text-text-muted">{s.desc}</p>
              <div className="mt-3 flex items-center gap-1.5">
                <div className="dot dot-ok" />
                <span className="text-xs text-text-faint">Ready</span>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
