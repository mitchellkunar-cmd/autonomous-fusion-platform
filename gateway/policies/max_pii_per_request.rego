package gateway.authz

# Deny if total PII count exceeds 500 per request.
# Fusion list queries (orgs, employees, invoices) routinely return
# hundreds of records.  The sanitizer still masks every PII item
# before Claude sees it, so raising the ceiling does not weaken
# the security posture — it only prevents false-positive blocks
# on legitimate bulk-data summarisation requests.
deny_max_pii[msg] if {
	input.total_pii_count > 500
	msg := sprintf("request contains %d PII items (max 500 allowed)", [input.total_pii_count])
}
