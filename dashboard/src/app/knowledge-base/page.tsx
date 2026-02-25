"use client";

import { useEffect, useState } from "react";

interface ModuleEntry {
  name: string;
  display_name: string;
  subject_areas: number;
  description: string;
}

interface SubjectArea {
  id: string;
  display_name: string;
  columns: number;
}

const modules: ModuleEntry[] = [
  {
    name: "financials",
    display_name: "Financials",
    subject_areas: 5,
    description:
      "AP Invoices, AP Payments, AR Transactions, GL Balances, FA Assets",
  },
  {
    name: "procurement",
    display_name: "Procurement",
    subject_areas: 4,
    description: "PO Headers, Requisitions, Negotiations, Suppliers",
  },
  {
    name: "hcm",
    display_name: "HCM",
    subject_areas: 5,
    description: "Workforce, Payroll, Absence, Talent, Recruiting",
  },
  {
    name: "scm",
    display_name: "SCM",
    subject_areas: 4,
    description: "Inventory, Sales Orders, Work Orders, Item Costing",
  },
  {
    name: "ppm",
    display_name: "PPM",
    subject_areas: 3,
    description: "Projects, Expenditures, Grants",
  },
  {
    name: "cx",
    display_name: "CX",
    subject_areas: 4,
    description: "Leads, Opportunities, Service Requests, Campaigns",
  },
];

const kbTypes = [
  { id: "otbi", label: "OTBI Modules", count: modules.length },
  { id: "fbdi", label: "FBDI Templates", count: 12 },
  { id: "setup", label: "Setup Tasks", count: 7 },
  { id: "tests", label: "Test Suites", count: 2 },
];

export default function KnowledgeBasePage() {
  const [selectedType, setSelectedType] = useState("otbi");
  const [selectedModule, setSelectedModule] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState("");

  const filtered = modules.filter(
    (m) =>
      !searchQuery ||
      m.display_name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      m.description.toLowerCase().includes(searchQuery.toLowerCase())
  );

  return (
    <div>
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">Knowledge Base</h1>
          <p className="mt-1 text-sm text-gray-400">
            Browse and manage Oracle Fusion knowledge modules
          </p>
        </div>
        <div className="flex gap-2">
          <button className="btn-secondary text-xs">Import</button>
          <button className="btn-secondary text-xs">Export</button>
        </div>
      </div>

      {/* Search */}
      <div className="mt-6">
        <input
          type="text"
          className="input w-full max-w-md"
          placeholder="Search knowledge base..."
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
        />
      </div>

      {/* KB Type Tabs */}
      <div className="mt-4 flex gap-2">
        {kbTypes.map((t) => (
          <button
            key={t.id}
            className={`rounded-md px-3 py-1.5 text-xs font-medium transition-colors ${
              selectedType === t.id
                ? "bg-indigo-600 text-white"
                : "bg-gray-800 text-gray-400 hover:bg-gray-700"
            }`}
            onClick={() => {
              setSelectedType(t.id);
              setSelectedModule(null);
            }}
          >
            {t.label} ({t.count})
          </button>
        ))}
      </div>

      {/* Module List */}
      {selectedType === "otbi" && (
        <div className="mt-6 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {filtered.map((m) => (
            <div
              key={m.name}
              className={`cursor-pointer rounded-lg border p-4 transition-colors ${
                selectedModule === m.name
                  ? "border-indigo-600 bg-gray-900"
                  : "border-gray-800 bg-gray-900 hover:border-gray-700"
              }`}
              onClick={() =>
                setSelectedModule(
                  selectedModule === m.name ? null : m.name
                )
              }
            >
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold text-white">
                  {m.display_name}
                </h3>
                <span className="badge-blue">{m.subject_areas} SAs</span>
              </div>
              <p className="mt-2 text-xs text-gray-500">{m.description}</p>
            </div>
          ))}
        </div>
      )}

      {selectedType === "fbdi" && (
        <div className="mt-6">
          <div className="card">
            <p className="text-sm text-gray-400">
              FBDI template knowledge base containing 12 templates across AP,
              AR, GL, INV, and PO modules. Each template includes sheet
              definitions, column mappings, and validation rules.
            </p>
          </div>
        </div>
      )}

      {selectedType === "setup" && (
        <div className="mt-6">
          <div className="card">
            <p className="text-sm text-gray-400">
              Setup task knowledge base containing 7 module definitions with
              task IDs, FSM paths, dependencies, and REST API payloads for
              automating Oracle Fusion configuration.
            </p>
          </div>
        </div>
      )}

      {selectedType === "tests" && (
        <div className="mt-6 grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div className="card">
            <h3 className="text-sm font-semibold text-white">
              SCM Inventory Baseline
            </h3>
            <p className="mt-1 text-xs text-gray-500">
              5 endpoint accessibility tests for inventory APIs
            </p>
          </div>
          <div className="card">
            <h3 className="text-sm font-semibold text-white">
              ERP Financials Baseline
            </h3>
            <p className="mt-1 text-xs text-gray-500">
              4 endpoint accessibility tests for financial APIs
            </p>
          </div>
        </div>
      )}
    </div>
  );
}
