package gateway.authz_test

import rego.v1
import data.gateway.authz

test_no_warn_no_prod_creds if {
	count(authz.warn_prod_credentials) == 0 with input as {
		"sanitized_prompt": "Connect to dev.database.example.com for testing",
	}
}

test_warn_prod_database if {
	count(authz.warn_prod_credentials) > 0 with input as {
		"sanitized_prompt": "Connect to prod.database.example.com and run the migration",
	}
}

test_warn_prod_oraclecloud if {
	count(authz.warn_prod_credentials) > 0 with input as {
		"sanitized_prompt": "Call the API at erp-prod.oraclecloud.com/fscmRestApi",
	}
}

test_warn_jdbc_prod if {
	count(authz.warn_prod_credentials) > 0 with input as {
		"sanitized_prompt": "Use jdbc:oracle:thin:@prod-host:1521/ORCL",
	}
}

test_no_warn_staging_database if {
	count(authz.warn_prod_credentials) == 0 with input as {
		"sanitized_prompt": "Connect to staging.database.example.com",
	}
}
