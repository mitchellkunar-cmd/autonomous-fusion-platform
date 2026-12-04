# Autonomous Fusion Platform

A four-layer platform that enables enterprises to safely use AI-powered tools for Oracle Fusion Cloud development, testing, and operations.

> **Status:** This is a reference implementation built in February 2026, not an actively developed product. It shows how to put a policy-enforcing gateway between enterprise users and an AI model, and how agents sit behind it.

## Architecture

| Layer | Purpose | Status |
|-------|---------|--------|
| Layer 1 — Secure AI Gateway | Data security, sanitization, audit logging, policy enforcement | **Built and tested**: Go gateway, OPA policies, audit log, dashboard |
| Layer 2 — Autonomous Implementors | AI agents that build and configure Oracle Fusion | Prototype agents for FBDI data loads, setup and OTBI reports |
| Layer 3 — Autonomous Testers | AI agents that validate configurations and run tests | Prototype test agent |
| Layer 4 — Autonomous Users | AI agents that operate within Fusion as end users | Architecture only |

About 500 automated tests: 161 Go (gateway), 311 Python (agents and API) and 29 OPA policy tests. Infrastructure is defined in Terraform for Oracle Cloud Infrastructure.

Every AI interaction across every layer routes through the Secure AI Gateway.

## Layer 1 — Secure AI Gateway

The Gateway is a reverse proxy between developers/agents and the Anthropic Claude API:

```
Developer/Agent → Gateway → Auth → Sanitize/Mask → Policy Check → Anthropic API → Re-map/Filter/Log → Developer/Agent
```

### Components

- **Go Reverse Proxy** — High-performance request routing
- **Sanitization Engine** — Pattern-based, dictionary, and Oracle Fusion-specific data masking
- **Token Mapper** — Session-scoped in-memory mapping (never persisted)
- **Policy Engine** — OPA/Rego policy enforcement
- **Audit Logger** — Full interaction logging
- **Admin Dashboard** — Next.js UI for policy and audit management

## Quick Start

```bash
# Gateway
cd gateway && go run cmd/gateway/main.go

# Dashboard
cd dashboard && npm run dev

# Infrastructure (dev)
cd infra/environments/dev && terraform init && terraform plan
```

## Tech Stack

- **Gateway**: Go
- **Dashboard**: Next.js + React + Tailwind
- **Infrastructure**: Terraform on OCI
- **Policy Engine**: Open Policy Agent (OPA) + Rego
- **Token Store**: Redis (OCI Cache)
- **Audit Storage**: OCI Object Storage

## Documentation

- [Architecture](docs/architecture.md)
- [API Reference](docs/api.md)
- [Deployment Guide](docs/deployment.md)
