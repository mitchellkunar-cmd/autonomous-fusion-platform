package gateway.authz_test

import rego.v1
import data.gateway.authz

test_allow_low_pii if {
	count(authz.deny_max_pii) == 0 with input as {"total_pii_count": 3}
}

test_allow_exactly_5_pii if {
	count(authz.deny_max_pii) == 0 with input as {"total_pii_count": 5}
}

test_deny_6_pii if {
	count(authz.deny_max_pii) > 0 with input as {"total_pii_count": 6}
}

test_deny_high_pii if {
	count(authz.deny_max_pii) > 0 with input as {"total_pii_count": 20}
}
