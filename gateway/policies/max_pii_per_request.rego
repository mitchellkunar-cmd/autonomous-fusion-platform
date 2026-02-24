package gateway.authz

# Deny if total PII count exceeds 5 per request
deny_max_pii[msg] if {
	input.total_pii_count > 5
	msg := sprintf("request contains %d PII items (max 5 allowed)", [input.total_pii_count])
}
