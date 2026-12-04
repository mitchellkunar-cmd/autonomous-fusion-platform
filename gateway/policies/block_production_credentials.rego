package gateway.authz

import rego.v1

# Warn (sanitize-and-forward) if prompt contains production credential patterns.
# The sanitizer masks API keys and connection strings — log a warning but allow through.
warn_prod_credentials[msg] if {
	some pattern in prod_patterns
	contains(input.sanitized_prompt, pattern)
	msg := sprintf("prompt contains production credential pattern: %s — sanitized and forwarded", [pattern])
}

prod_patterns := [
	"prod.database",
	"production.database",
	"prod-db.",
	"jdbc:oracle:thin:@prod",
	"prod.oraclecloud.com",
	"prod.integration.ocp.oraclecloud.com",
	"api-key: sk-prod",
	"api_key=sk-prod",
]
