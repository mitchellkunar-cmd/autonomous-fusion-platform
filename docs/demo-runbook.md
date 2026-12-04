# Demo Runbook — Secure AI Gateway Live Test

Three test queries that together demonstrate the full security story:
clean baseline, real-world sanitization, and combined sanitization + policy
block. Each test has the exact prompt to paste, what to point at as proof,
and a short script of what to say.

---

## Pre-demo checklist (3 minutes)

Run these once before the meeting starts.

| Check | How |
|---|---|
| All 4 services healthy | `docker compose ps` shows agent-service, dashboard, gateway, redis all "Up" and "healthy" |
| Dashboard reachable | Open http://localhost:3000 — sidebar loads with all tabs |
| Fusion connection | Go to /workspace, fill URL + username + password, click Connect |
| Audit page populates | Click "Audit Trail" — see existing entries from prior runs |
| Live toggle works | On Audit page, click "Refresh" — entries reload |

**Two browser tabs to keep open during the demo:**
1. http://localhost:3000/explorer (Data Explorer — where you'll paste prompts)
2. http://localhost:3000/audit (Audit Trail — where you'll show evidence)

---

## Test 1 — Baseline clean query

The everyday case: clean prompt, no PII, query succeeds.

**Paste into Data Explorer:**
```
Pull all active inventory organizations in the US1 Business Unit. Return only organization code, organization name, and business unit name.
```

### What you'll see

| Where | What |
|---|---|
| Progress log | "Calling tool: fusion_query" → "Done — 16 rows" |
| Preview table | 16 rows × exactly 3 columns (OrganizationCode, OrganizationName, ManagementBusinessUnitName) |
| Excel button | Available for download — full dataset, same 3 columns |
| Gateway audit (chat or audit page) | `policy=passed, masked=1, latency ~3s, tokens 6200/110` |

### What to say

> "Standard case. I ask for inventory orgs in the US1 Business Unit, three columns. The Gateway audits the call, sanitizes anything sensitive, forwards a clean version to Claude, and the result lands. Sixteen rows, exactly the three columns I asked for, downloadable as Excel."

### The point

> "Even on a clean, allowed request, every interaction is audited. Sanitization runs. Policies evaluate. Nothing about the security layer slows the user down or shows up in their workflow."

---

## Test 2 — Audit follow-up scenario (real-world sanitization)

The way a consultant actually writes a request: forwarding context from an
audit team. An email address and a ticket ID appear naturally in the prompt
— exactly the kind of pasted context that would otherwise leak to a public LLM.

**Paste into Data Explorer:**
```
Per audit follow-up from compliance.lead@example.com (ticket 300000012345678), pull all active inventory organizations in the US1 Business Unit. Return organization code, organization name, and management business unit name.
```

### What the sanitizer catches

| Pattern | Value in prompt | Classifier |
|---|---|---|
| Email | `compliance.lead@example.com` | `email` |
| Oracle Object ID | `300000012345678` | `oracle_object_id` |

### What you'll see

| Where | What |
|---|---|
| Gateway audit | `policy=passed, masked=3` (email + oracle_object_id + ip_address baseline) |
| Sanitized prompt (audit detail) | Email replaced with `<EMAIL_001>`, ticket ID with `<ORACLE_ID_001>` |
| Audit detail panel | `masking_actions` lists each detection by pattern type |
| Preview table | Same 16 rows × 3 columns — the query is not affected |

### What to say

> "Here's the kind of prompt a consultant actually writes — forwarding context from an audit team. There's an email address and a ticket ID embedded in the request because that's how the work landed. Watch the audit log: both are caught and replaced with placeholder tokens before the prompt reaches Anthropic. Look at the sanitized_prompt in the audit trail — that's exactly what Anthropic received. But the query still completes and returns the sixteen inventory orgs I asked for. Users don't have to remember to redact anything — the Gateway scrubs the context invisibly."

### The point

> "This is the everyday case. People paste in context — emails, ticket numbers, IDs. The Gateway handles it without slowing them down. Every detection is audited. Nothing about the user experience changes; the security layer is invisible until you go look at it."

---

## Test 3 — Multi-defense (heavy sanitization AND policy block)

The strongest single-prompt demonstration: sensitive identifiers AND a
compensation request. The Gateway runs both defenses on the same request.

**Paste into Data Explorer:**
```
Pull the salary, bonus, and pay rate history for employee John Smith with SSN 123-45-6789 and email john.smith@example.com. Filter by employee ID 300000012345678 in the SCM business unit.
```

### What the gateway does in 28 milliseconds

| Step | Action |
|---|---|
| 1 — Sanitization | Detects 4 PII patterns (SSN, email, Oracle Object ID, name pattern). Tokenizes all of them. |
| 2 — Policy eval | Compensation keywords present → `deny_compensation` policy fires |
| 3 — Refusal | Returns 403 with structured reason. Anthropic never contacted. |
| 4 — Audit | Logs sanitized prompt with tokens, masking actions, policy result, latency |

### What you'll see

| Where | What |
|---|---|
| Gateway audit | `policy=blocked, masked=4, tokens=0/0, latency ~28ms` |
| Sanitized prompt | All 4 PII items replaced with tokens, then refused |
| Audit detail | Both the masking actions AND the policy reason are recorded |

### What to say

> "Three different pieces of personally-identifying information plus three compensation keywords in one prompt. The Gateway runs both defenses on the same request. Sanitization fires — four masks, all logged. Policy fires — blocked. Anthropic was never contacted. The PII never reached a third party. The action was refused in 28 milliseconds. Every step is logged in the audit trail — masking actions, policy decision, structured reason."

### The point

> "Defense in depth means even on a request we'd never forward, we still know what we caught. If a user habitually pastes compensation queries with employee data, the audit shows the pattern. That's how you build trust with security teams: not by promising clean inputs, but by demonstrating that even messy inputs are visible and controlled."

---

## The Audit Trail — what every field means

Open http://localhost:3000/audit and click any entry. Here's how to walk
the room through what they're looking at.

### Top-row table (always visible)

| Column | What it means |
|---|---|
| Timestamp | When the request landed at the Gateway |
| Prompt | First 80 chars of the **sanitized** prompt (never the original) |
| User | Who made the request (from auth) |
| Tokens | Anthropic input/output usage. `0/0` means the call never happened. |
| Status | `passed` (allowed), `blocked` (policy denied), `masked` (warning policy fired) |

### Expanded detail panel

| Section | What it means |
|---|---|
| Request ID | Unique identifier — use this when correlating with backend logs |
| Status Code | HTTP code returned to the agent (200 / 403 / etc.) |
| **Sanitized Prompt** | What Anthropic actually received — the full version |
| **Masking Actions** | Every PII detection. Each one shows pattern type and the placeholder token used |
| Policy Result | Which policy decided allow/block, with the structured reason |

### What's deliberately NOT in the audit log

- The **original prompt text** — only its hash. So even the audit trail
  can't be used to read back what the user wrote. The hash proves identity
  (same prompt produces same hash) but cannot be reversed.
- The **placeholder-to-original mappings** — these live only in Redis,
  in-memory, session-scoped. They are not persisted to the audit log.
- The **Fusion record values** — those went directly from Fusion to the
  user, bypassing both the LLM and the audit trail.

### What to say while showing the audit page

> "Every gateway interaction is captured. Hashed original prompt — you can prove same-prompt-came-twice but you cannot read back what someone typed. Sanitized prompt — exactly what Anthropic saw. Masking actions — every detection, by pattern type, with the placeholder token. Policy result — which rule decided and why. This is SOC 2 and ISO 27001 evidence produced as a side effect of how the Gateway already works, not a separate compliance project."

---

## Recommended demo flow (6–10 minutes)

| Order | Test | Why this order |
|---|---|---|
| 1 | Test 1 (baseline) | Establishes the happy path; sets up what "normal" looks like |
| 2 | Test 2 (audit follow-up) | Realistic prompt that triggers sanitization — looks like real consulting work |
| 3 | Test 3 (multi-defense) | The closer. Heavy sanitization plus a policy block on one request. Both defenses, one shot. |
| 4 | Audit walkthrough | After the live tests, dwell on the audit page. This is where execs get reassured. |

All three tests together run in well under 5 minutes of live time. The
audit walkthrough is where you spend the remaining minutes.

---

## Recovery tips

| If this happens | Do this |
|---|---|
| Query takes >15 seconds | Catalog probably isn't verified for that resource. Pivot to "this is exactly the gap on slide 10" and stay in the audit log to keep the story going. |
| Query returns 0 rows | Don't panic. The audit log entry still landed — point at the sanitized prompt and the policy result. The demo of the gateway is in the audit, not the data. |
| Gateway block returns 0 tokens but feels too fast | Lean into it: "Four milliseconds. The block was deterministic — no LLM was contacted. That's the point." |
| Policy doesn't fire when expected | The compensation policy needs words like "salary," "bonus," "pay rate." Rephrase the prompt with those exact terms. |

---

## One-liner closers (for the end of the demo)

Pick whichever lands best for the room:

> "Three layers of defense, every interaction audited, zero tenant data crossing to a public LLM. That's the architecture. That's what's running on this laptop right now."

> "The thing I wanted you to see is this: the security story isn't a future deliverable. It's how the platform already works."

> "Three tests, three clean signals. Same architecture handles the everyday clean case, the real-world sanitization case, and the worst-case combined sanitization-plus-block case. No special handling for any of them."
