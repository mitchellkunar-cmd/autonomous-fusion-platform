#!/usr/bin/env bash
set -euo pipefail

# End-to-end OCI connectivity test.
#
# Checks Instance Principal auth, Vault secret read, and network connectivity.
#
# Environment:
#   OCI_VAULT_OCID        Vault OCID to test against
#   TEST_SECRET_OCID      A secret OCID to attempt reading
#   OCI_REGION            Region (default: us-ashburn-1)
#   FUSION_REST_URL       Optional Fusion REST endpoint to test connectivity

REGION="${OCI_REGION:-us-ashburn-1}"
PASS=0
FAIL=0

pass() { echo "  [PASS] $1"; PASS=$((PASS + 1)); }
fail() { echo "  [FAIL] $1: $2"; FAIL=$((FAIL + 1)); }

echo "=== OCI Connectivity Tests ==="
echo "Region: ${REGION}"
echo ""

# ── 1. Instance Principal / OCI CLI Auth ─────────────────────────────────────
echo "-- 1. OCI CLI Authentication"
if oci iam region list --output table >/dev/null 2>&1; then
  pass "OCI CLI authenticated successfully"
else
  if oci iam region list --auth instance_principal --output table >/dev/null 2>&1; then
    pass "OCI CLI authenticated via Instance Principal"
  else
    fail "OCI CLI auth" "Neither config file nor Instance Principal auth succeeded"
  fi
fi

# ── 2. Vault Secret Read ────────────────────────────────────────────────────
echo "-- 2. Vault Secret Read"
if [[ -n "${TEST_SECRET_OCID:-}" ]]; then
  if oci secrets secret-bundle get --secret-id "$TEST_SECRET_OCID" --stage CURRENT >/dev/null 2>&1; then
    pass "Read secret ${TEST_SECRET_OCID:0:30}..."
  elif oci secrets secret-bundle get --secret-id "$TEST_SECRET_OCID" --stage CURRENT --auth instance_principal >/dev/null 2>&1; then
    pass "Read secret via Instance Principal ${TEST_SECRET_OCID:0:30}..."
  else
    fail "Vault read" "Could not read secret ${TEST_SECRET_OCID:0:30}..."
  fi
else
  echo "  [SKIP] TEST_SECRET_OCID not set"
fi

# ── 3. Network Connectivity — Vault Endpoint ────────────────────────────────
echo "-- 3. Network Connectivity"
VAULT_ENDPOINT="https://vaults.${REGION}.oci.oraclecloud.com"
if curl -sf --max-time 5 -o /dev/null "$VAULT_ENDPOINT" 2>/dev/null; then
  pass "Vault endpoint reachable: ${VAULT_ENDPOINT}"
else
  # OCI Vault returns 401/404 but that still means reachable
  HTTP_CODE=$(curl -s --max-time 5 -o /dev/null -w "%{http_code}" "$VAULT_ENDPOINT" 2>/dev/null || echo "000")
  if [[ "$HTTP_CODE" != "000" ]]; then
    pass "Vault endpoint reachable (HTTP ${HTTP_CODE}): ${VAULT_ENDPOINT}"
  else
    fail "Vault endpoint" "Cannot reach ${VAULT_ENDPOINT}"
  fi
fi

if [[ -n "${FUSION_REST_URL:-}" ]]; then
  HTTP_CODE=$(curl -s --max-time 10 -o /dev/null -w "%{http_code}" "$FUSION_REST_URL" 2>/dev/null || echo "000")
  if [[ "$HTTP_CODE" != "000" ]]; then
    pass "Fusion REST reachable (HTTP ${HTTP_CODE}): ${FUSION_REST_URL}"
  else
    fail "Fusion REST" "Cannot reach ${FUSION_REST_URL}"
  fi
else
  echo "  [SKIP] FUSION_REST_URL not set"
fi

# ── Summary ──────────────────────────────────────────────────────────────────
echo ""
echo "=== Results: ${PASS} passed, ${FAIL} failed ==="
exit "$FAIL"
