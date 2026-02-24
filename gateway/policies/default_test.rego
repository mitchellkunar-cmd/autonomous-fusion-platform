package gateway.authz_test

import rego.v1
import data.gateway.authz

# --- Role-based allow ---

test_allow_admin if {
	authz.allow with input as {"user_role": "admin"}
}

test_allow_developer if {
	authz.allow with input as {"user_role": "developer"}
}

test_allow_policy_manager if {
	authz.allow with input as {"user_role": "policy_manager"}
}

test_deny_read_only if {
	count(authz.deny_role) > 0 with input as {"user_role": "read_only"}
}

test_deny_empty_role if {
	count(authz.deny_role) > 0 with input as {"user_role": ""}
}

test_not_allow_auditor if {
	not authz.allow with input as {"user_role": "auditor"}
}
