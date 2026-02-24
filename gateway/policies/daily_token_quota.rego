package gateway.authz

# Deny if user has exceeded 200K tokens today
# The token tracker provides daily_tokens_used in the input
deny_token_quota[msg] if {
	input.daily_tokens_used > 200000
	msg := sprintf("daily token quota exceeded: %d tokens used (limit 200000)", [input.daily_tokens_used])
}
