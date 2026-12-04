package gateway.authz

import rego.v1

# Hard block on any prompt that mentions compensation/payroll keywords.
# Rationale: salary, bonus, and pay data is sensitive even without
# person identifiers attached — knowing salary BANDS or comp STRUCTURE
# is itself confidential. Block before sanitization.
deny_compensation[msg] if {
	has_compensation_keyword
	msg := "prompt contains compensation/payroll keywords — blocked by policy block_compensation_keywords"
}

# Belt-and-suspenders warn rule: if deny somehow doesn't fire (e.g., policy
# disabled) but the request still combines comp keywords with person PII,
# log a warning before forwarding.
warn_compensation[msg] if {
	has_compensation_keyword
	has_person_identifier
	msg := "prompt contains compensation data combined with person identifiers — PII sanitized and forwarded"
}

has_compensation_keyword if {
	compensation_patterns := ["salary", "compensation", "bonus", "pay rate", "base pay", "annual pay", "wage"]
	some pattern in compensation_patterns
	contains(lower(input.sanitized_prompt), pattern)
}

has_person_identifier if {
	some pii in input.pii_detected
	pii.category in {"ssn", "email"}
}

lower(s) := result if {
	chars := split(s, "")
	mapped := [c |
		some i
		ch := chars[i]
		c := _lower_char(ch)
	]
	result := concat("", mapped)
}

_lower_char(c) := output if {
	upper := "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
	low := "abcdefghijklmnopqrstuvwxyz"
	idx := indexof(upper, c)
	idx >= 0
	output := substring(low, idx, 1)
}

_lower_char(c) := c if {
	upper := "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
	indexof(upper, c) < 0
}
