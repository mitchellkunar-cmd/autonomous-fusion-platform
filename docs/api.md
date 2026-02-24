# Gateway API Reference

## Base URL

```
https://<gateway-host>:8080
```

## Endpoints

### Health Check

```
GET /health
```

Returns gateway health status. No authentication required.

**Response:**
```json
{"status": "ok"}
```

### Proxy to Anthropic API

```
POST /v1/messages
```

Proxies requests to the Anthropic Messages API with sanitization, policy enforcement, and audit logging applied.

**Headers:**
| Header | Required | Description |
|--------|----------|-------------|
| Authorization | Yes | Bearer token for authentication |
| X-User-ID | No | User identifier (for audit/policy) |
| X-User-Email | No | User email (for audit) |
| X-User-Role | No | User role: admin, policy_manager, developer, auditor, read_only |
| Content-Type | Yes | application/json |

**Request Body:** Standard Anthropic Messages API format.

**Response:** Standard Anthropic Messages API response with any masked tokens restored.

## Roles

| Role | Permissions |
|------|-------------|
| admin | Full access to all endpoints and admin dashboard |
| policy_manager | Manage policies, view audit logs |
| developer | Send prompts through the gateway |
| auditor | View audit logs (read-only) |
| read_only | View dashboard only, cannot send prompts |

## Error Responses

| Code | Description |
|------|-------------|
| 401 | Missing or invalid authorization |
| 403 | Policy denied the request |
| 429 | Rate limit exceeded |
| 502 | Upstream (Anthropic) request failed |
