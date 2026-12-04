# Autonomous Fusion Platform

A four-layer platform that enables enterprises to safely use AI-powered tools for Oracle Fusion Cloud development, testing, and operations. Every AI interaction routes through a Secure AI Gateway for data protection, policy enforcement, and audit logging.

> **Status:** This is a reference implementation built in early 2026, not an actively developed product. It shows how to put a policy-enforcing gateway between enterprise users and an AI model, and how agents sit behind it. Layers 1 to 3 are built and tested. Layer 4 is architecture only.

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                     Admin Dashboard (:3000)                     │
│  Next.js · 9 pages · Dark theme · App Router · Tailwind        │
└──────────────┬────────────────────────────┬─────────────────────┘
               │                            │
               ▼                            ▼
┌──────────────────────────┐  ┌──────────────────────────────────┐
│  Secure AI Gateway (:8080)│  │   Agent Service (:8000)          │
│  Go reverse proxy         │  │   FastAPI + WebSocket streaming  │
│  ┌──────────┐ ┌─────────┐│  │   ┌──────┐ ┌─────┐ ┌──────┐    │
│  │Sanitizer │ │ Policy  ││  │   │ FBDI │ │Setup│ │ Test │    │
│  │Engine    │ │ Engine  ││  │   │Agent │ │Agent│ │Agent │    │
│  └──────────┘ └─────────┘│  │   └──────┘ └─────┘ └──────┘    │
│  ┌──────────┐ ┌─────────┐│  │   ┌──────┐ ┌─────────────────┐  │
│  │Token Map │ │ Audit   ││  │   │ OTBI │ │ Knowledge Base  │  │
│  │(Redis)   │ │ Logger  ││  │   │Agent │ │ (JSON modules)  │  │
│  └──────────┘ └─────────┘│  │   └──────┘ └─────────────────┘  │
└──────────────┬───────────┘  └──────────────┬───────────────────┘
               │                              │
               ▼                              ▼
       Anthropic Claude API          Oracle Fusion Cloud REST APIs
```

## Layer Status

| Layer | Purpose | Status | Tests |
|-------|---------|--------|-------|
| Layer 1 — Secure AI Gateway | Data security, sanitization, audit, policy | Built | 155 |
| Layer 2 — Autonomous Implementors | OTBI, FBDI, Setup agents | Built | 281 |
| Layer 3 — Autonomous Testers | Test/validation agent | Built | 30 |
| FastAPI Agent Service | REST + WebSocket API for all agents | Built | 30 |
| Admin Dashboard | 9-page Next.js application | Built | Build verified |
| Docker Infrastructure | Compose with 4 services | Built | — |
| Layer 4 — Autonomous Users | Agents that operate Fusion as end users | Architecture only | — |
| **Total** | | | **466** |

## Project Structure

```
autonomous-fusion-platform/
├── gateway/                          # Layer 1 — Go reverse proxy (155 tests)
│   ├── cmd/gateway/main.go
│   └── internal/
│       ├── proxy/                    # Reverse proxy core
│       ├── sanitizer/                # PII detection & masking
│       │   ├── patterns.go           #   Regex: SSN, credit card, email, phone
│       │   ├── dictionary.go         #   Custom term masking
│       │   └── oracle.go             #   Fusion-specific: object IDs, Fast Formula, FBDI
│       ├── tokenmap/                 # Session-scoped token ↔ original mapping
│       ├── policy/                   # OPA/Rego policy evaluation
│       ├── audit/                    # Interaction audit logging
│       └── auth/                     # SAML/OIDC + RBAC
│
├── agents/                           # Layer 2 & 3 — Python agents (311 tests)
│   ├── pyproject.toml                # Hatch build, Python ≥3.11
│   ├── knowledge_base/               # Shared Oracle Fusion knowledge
│   │   ├── modules/                  #   OTBI: 6 modules, 25 subject areas, 200+ columns
│   │   ├── fbdi/                     #   FBDI: 5 modules, 12+ templates
│   │   ├── setup/                    #   Setup: 7 modules, 40+ tasks with dependencies
│   │   └── tests/                    #   Test: 2 baseline regression suites
│   │
│   ├── otbi_agent/                   # OTBI analysis generator (50 tests)
│   │   ├── gateway_client.py         #   httpx → Gateway /v1/messages
│   │   ├── subject_area_resolver.py  #   LLM call 1: query → module + subject area
│   │   ├── analysis_builder.py       #   LLM call 2: resolved → full analysis def
│   │   ├── validator.py              #   Check columns/filters against KB
│   │   └── kb_updater.py             #   Learn unknown columns (filelock + atomic write)
│   │
│   ├── fbdi_agent/                   # FBDI file generator (64 tests)
│   │   ├── template_resolver.py      #   LLM call 1: instruction → template ID
│   │   ├── file_generator.py         #   LLM call 2: template → full file definition
│   │   ├── data_mapper.py            #   CSV/JSON → sheet data with column mapping
│   │   ├── multi_sheet_handler.py    #   Multi-sheet FBDI orchestration
│   │   ├── validator.py              #   Required fields, types, cross-sheet refs
│   │   └── kb_updater.py             #   Learn new templates
│   │
│   ├── setup_agent/                  # Setup plan generator (79 tests)
│   │   ├── task_resolver.py          #   LLM call 1: instruction → task IDs
│   │   ├── dependency_engine.py      #   Topological sort, cycle detection
│   │   ├── plan_generator.py         #   LLM call 2: tasks → ordered plan + payloads
│   │   ├── payload_generator.py      #   REST payload generation with type coercion
│   │   ├── validator.py              #   Required params, valid_values, dependencies
│   │   └── kb_updater.py             #   Learn new tasks/modules
│   │
│   ├── test_agent/                   # Test/validation agent (88 tests)
│   │   ├── fusion_client.py          #   Read-only REST client (blocks POST/PUT/DELETE)
│   │   ├── test_generator.py         #   Generate tests from FBDI/setup/config
│   │   ├── test_executor.py          #   Execute plans, evaluate results, dependencies
│   │   ├── test_plan_generator.py    #   LLM or deterministic plan creation
│   │   ├── ess_monitor.py            #   ESS job polling + error report parsing
│   │   ├── comparison_engine.py      #   Before/after snapshot comparison
│   │   ├── regression_builder.py     #   Save passing tests as regression suites
│   │   └── report_generator.py       #   JSON + text + rich console reports
│   │
│   ├── api/                          # FastAPI agent service (30 tests)
│   │   ├── main.py                   #   CORS, lifespan, router registration
│   │   ├── auth.py                   #   Bearer token validation
│   │   ├── config.py                 #   Pydantic settings (AGENT_ env prefix)
│   │   ├── jobs.py                   #   Thread-safe in-memory job store
│   │   └── routes/
│   │       ├── fbdi.py               #   POST /v1/agents/fbdi
│   │       ├── setup.py              #   POST /v1/agents/setup
│   │       ├── test.py               #   POST /v1/agents/test
│   │       ├── jobs.py               #   GET /v1/agents/status/{id}, /jobs
│   │       ├── stream.py             #   WS /v1/agents/stream/{id}
│   │       └── health.py             #   GET /health
│   │
│   └── tests/                        # 34 test files, 311 tests total
│
├── dashboard/                        # Admin dashboard — Next.js 14 + Tailwind
│   ├── src/
│   │   ├── app/
│   │   │   ├── page.tsx              #   Dashboard Home — stats, health, activity
│   │   │   ├── workspace/page.tsx    #   Agent Workspace — NL chat, auto-detect, WS stream
│   │   │   ├── fbdi/page.tsx         #   FBDI Studio — 4-step wizard, column review
│   │   │   ├── setup/page.tsx        #   Setup Planner — dependency tree, plan export
│   │   │   ├── tests/page.tsx        #   Test Center — run/results/suites tabs
│   │   │   ├── audit/page.tsx        #   Audit Trail — paginated, filters, CSV export
│   │   │   ├── policies/page.tsx     #   Policy Manager — list, Rego editor, CRUD
│   │   │   ├── knowledge-base/       #   Knowledge Base — browse, search, import/export
│   │   │   └── settings/page.tsx     #   Settings — connections, API keys, system health
│   │   ├── components/
│   │   │   └── Sidebar.tsx           #   Dark sidebar, 5 sections, 9 nav items
│   │   └── lib/api/
│   │       ├── gateway.ts            #   Gateway client (port 8080)
│   │       └── agents.ts             #   Agent service client (port 8000) + WS streaming
│   └── package.json
│
├── docker/
│   ├── gateway.Dockerfile
│   ├── dashboard.Dockerfile
│   └── agent-service.Dockerfile
│
├── docker-compose.yml                # 4 services: redis, gateway, agent-service, dashboard
│
└── infra/                            # Terraform modules for OCI
    └── modules/                      # network, compute, database, cache, storage, vault, iam
```

## Quick Start

### Local Development

```bash
# 1. Gateway (Go)
cd gateway && go run cmd/gateway/main.go        # Starts on :8080

# 2. Agent Service (Python)
cd agents && pip install -e ".[dev]"
cd agents && uvicorn api.main:app --reload      # Starts on :8000

# 3. Dashboard (Next.js)
cd dashboard && npm install && npm run dev       # Starts on :3000
```

### Docker Compose

```bash
docker compose build
docker compose up       # redis:6379, gateway:8080, agent-service:8000, dashboard:3000
```

### Run Tests

```bash
# Gateway — 155 Go tests
cd gateway && go test ./...

# Agents — 311 Python tests
cd agents && pytest tests/ -v

# Dashboard — build verification
cd dashboard && npx next build

# All at once
cd gateway && go test ./... && cd ../agents && pytest tests/ -v
```

## API Endpoints

### Gateway (`:8080`)

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/v1/messages` | Proxy to Anthropic API (sanitize → forward → re-map) |
| `GET` | `/health` | Gateway health + version |
| `GET` | `/api/v1/stats/usage` | Usage statistics |
| `GET` | `/api/v1/audit/logs` | Paginated audit log (filters: user, status, date range) |
| `GET` | `/api/v1/policies` | List OPA policies |
| `POST` | `/api/v1/policies` | Create policy |
| `PUT` | `/api/v1/policies/:id` | Update policy |
| `DELETE` | `/api/v1/policies/:id` | Delete policy |

### Agent Service (`:8000`)

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/v1/agents/fbdi` | Start FBDI agent job |
| `POST` | `/v1/agents/setup` | Start Setup agent job |
| `POST` | `/v1/agents/test` | Start Test agent job |
| `GET` | `/v1/agents/status/:id` | Job status + result |
| `GET` | `/v1/agents/jobs` | List recent jobs |
| `WS` | `/v1/agents/stream/:id` | Real-time progress streaming |
| `GET` | `/health` | Agent service health |

## Agent Details

### OTBI Agent

Generates Oracle OTBI analysis definitions from natural language. Two-phase LLM architecture:

1. **Resolver** — maps query to module + subject area using KB summary
2. **Builder** — generates full analysis definition (columns, filters, sorting, grouping)

Knowledge base covers 6 modules (Financials, Procurement, HCM, SCM, PPM, CX) with 25 subject areas and 200+ columns using real Oracle OTBI identifiers.

### FBDI Agent

Generates Oracle FBDI (File-Based Data Import) file definitions. Supports multi-sheet templates with column mapping, type validation, and cross-sheet reference checking. Knowledge base covers 12+ templates across AP, AR, GL, INV, and PO.

### Setup Agent

Generates Oracle Fusion setup plans with dependency resolution. Topological sort ensures correct task ordering. Validates required parameters, FSM paths, and REST payloads against the knowledge base. Covers 7 SCM/ERP modules with 40+ setup tasks.

### Test Agent

Read-only validation agent that never modifies Fusion data:

- **Test Generator** — creates tests from FBDI imports, setup plans, or config payloads
- **Test Executor** — runs tests via GET requests, respects dependency chains
- **ESS Monitor** — polls job status, parses error reports, extracts row-level failures
- **Comparison Engine** — before/after snapshots with delta detection
- **Regression Builder** — saves passing tests as reusable regression suites

## Tech Stack

| Component | Technology |
|-----------|-----------|
| Gateway | Go 1.22+, `net/http`, `slog` |
| Agents | Python 3.11+, Pydantic v2, httpx |
| Agent API | FastAPI, uvicorn, WebSocket |
| Dashboard | Next.js 14, React 18, Tailwind 3.4 |
| Policy Engine | Open Policy Agent + Rego |
| Token Store | Redis 7 |
| Infrastructure | Terraform on OCI |

## Environment Variables

```bash
# Gateway
ANTHROPIC_API_KEY=           # Anthropic API key
GATEWAY_PORT=8080            # Gateway listen port
REDIS_URL=redis://localhost:6379

# Agent Service
AGENT_GATEWAY_URL=http://localhost:8080
AGENT_GATEWAY_API_KEY=       # Gateway API key
AGENT_PORT=8000

# Dashboard
NEXT_PUBLIC_GATEWAY_URL=http://localhost:8080
NEXT_PUBLIC_AGENT_URL=http://localhost:8000
NEXT_PUBLIC_AGENT_WS_URL=ws://localhost:8000
```

## Documentation

- [Architecture](docs/architecture.md)
- [API Reference](docs/api.md)
- [Deployment Guide](docs/deployment.md)
