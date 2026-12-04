package gateway.authz

import rego.v1

# Warn (sanitize-and-forward) for prompts about security roles or data access policies.
# Log for audit review but allow the request through.
warn_security_review[msg] if {
	has_security_keyword
	msg := "prompt references security roles or data access policies — flagged for review"
}

has_security_keyword if {
	security_patterns := [
		"security role",
		"data role",
		"duty role",
		"job role",
		"abstract role",
		"data access",
		"data security",
		"security profile",
		"security policy",
		"GRANT ",
		"REVOKE ",
		"privilege",
		"entitlement",
	]
	some pattern in security_patterns
	contains(input.sanitized_prompt, pattern)
}
