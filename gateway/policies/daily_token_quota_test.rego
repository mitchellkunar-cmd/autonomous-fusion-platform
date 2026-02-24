package gateway.authz_test

import rego.v1
import data.gateway.authz

test_allow_under_quota if {
	count(authz.deny_token_quota) == 0 with input as {
		"daily_tokens_used": 50000,
	}
}

test_allow_at_quota if {
	count(authz.deny_token_quota) == 0 with input as {
		"daily_tokens_used": 200000,
	}
}

test_deny_over_quota if {
	count(authz.deny_token_quota) > 0 with input as {
		"daily_tokens_used": 200001,
	}
}

test_deny_way_over_quota if {
	count(authz.deny_token_quota) > 0 with input as {
		"daily_tokens_used": 500000,
	}
}
