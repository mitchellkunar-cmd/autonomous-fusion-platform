package gateway.authz_test

import rego.v1
import data.gateway.authz

test_allow_no_compensation if {
	count(authz.deny_compensation) == 0 with input as {
		"sanitized_prompt": "Write a GL journal entry",
		"pii_detected": [],
		"total_pii_count": 0,
	}
}

test_allow_compensation_no_person if {
	count(authz.deny_compensation) == 0 with input as {
		"sanitized_prompt": "What is the salary range for grade E4?",
		"pii_detected": [],
		"total_pii_count": 0,
	}
}

test_deny_salary_with_ssn if {
	count(authz.deny_compensation) > 0 with input as {
		"sanitized_prompt": "Set salary to 120000 for this employee",
		"pii_detected": [{"category": "ssn", "count": 1}],
		"total_pii_count": 1,
	}
}

test_deny_bonus_with_email if {
	count(authz.deny_compensation) > 0 with input as {
		"sanitized_prompt": "Calculate bonus for this person",
		"pii_detected": [{"category": "email", "count": 1}],
		"total_pii_count": 1,
	}
}

test_allow_compensation_with_oracle_id_only if {
	count(authz.deny_compensation) == 0 with input as {
		"sanitized_prompt": "Set salary for employee in business unit",
		"pii_detected": [{"category": "oracle_object_id", "count": 1}],
		"total_pii_count": 1,
	}
}
