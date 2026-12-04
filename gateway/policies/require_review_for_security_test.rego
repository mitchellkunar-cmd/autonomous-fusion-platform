package gateway.authz_test

import rego.v1
import data.gateway.authz

test_no_warn_no_security_keywords if {
	count(authz.warn_security_review) == 0 with input as {
		"sanitized_prompt": "Create a GL journal entry for December close",
	}
}

test_warn_security_role if {
	count(authz.warn_security_review) > 0 with input as {
		"sanitized_prompt": "Add the IT security role to the new hire",
	}
}

test_warn_data_access if {
	count(authz.warn_security_review) > 0 with input as {
		"sanitized_prompt": "Configure data access for the AP team",
	}
}

test_warn_grant if {
	count(authz.warn_security_review) > 0 with input as {
		"sanitized_prompt": "GRANT select privilege on invoices table",
	}
}

test_warn_data_security if {
	count(authz.warn_security_review) > 0 with input as {
		"sanitized_prompt": "Update the data security policy for the HR department",
	}
}
