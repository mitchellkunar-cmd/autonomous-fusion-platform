package gateway.authz

import rego.v1

# Default deny — must be explicitly allowed
default allow := false

# Allow requests from valid roles
allow if {
	input.user_role in {"admin", "policy_manager", "developer"}
}

# Deny read-only users from sending prompts
deny_role[msg] if {
	input.user_role == "read_only"
	msg := "read-only users cannot send prompts"
}

# Deny if no role assigned
deny_role[msg] if {
	input.user_role == ""
	msg := "no role assigned"
}
