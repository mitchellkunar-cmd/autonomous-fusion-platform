package gateway.authz_test

import rego.v1
import data.gateway.authz

test_allow_low_pii if {
	count(authz.deny_max_pii) == 0 with input as {"total_pii_count": 3}
}

test_allow_exactly_500_pii if {
	count(authz.deny_max_pii) == 0 with input as {"total_pii_count": 500}
}

test_allow_moderate_pii if {
	count(authz.deny_max_pii) == 0 with input as {"total_pii_count": 200}
}

test_deny_501_pii if {
	count(authz.deny_max_pii) > 0 with input as {"total_pii_count": 501}
}

test_deny_high_pii if {
	count(authz.deny_max_pii) > 0 with input as {"total_pii_count": 1000}
}
