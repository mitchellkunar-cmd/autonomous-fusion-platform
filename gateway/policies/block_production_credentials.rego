package gateway.authz

import rego.v1

# Deny if prompt contains production DB connection strings or prod API endpoints
deny_prod_credentials[msg] if {
	some pattern in prod_patterns
	contains(input.sanitized_prompt, pattern)
	msg := sprintf("prompt contains production credential pattern: %s", [pattern])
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
