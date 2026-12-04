package sanitizer

import "regexp"

// PatternDetector detects sensitive data using regex patterns.
type PatternDetector struct {
	patterns map[string]*regexp.Regexp
}

func NewPatternDetector() *PatternDetector {
	return &PatternDetector{
		patterns: map[string]*regexp.Regexp{
			"ssn":         regexp.MustCompile(`\b\d{3}-\d{2}-\d{4}\b`),
			"credit_card": regexp.MustCompile(`\b(?:\d[ -]*?){13,19}\b`),
			"email":       regexp.MustCompile(`\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b`),
			"phone_us":    regexp.MustCompile(`\b(?:\+1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b`),
			"api_key":     regexp.MustCompile(`(?i)(?:api[_-]?key|apikey|secret[_-]?key)\s*[:=]\s*["']?([A-Za-z0-9\-_]{20,})["']?`),
			"db_conn":     regexp.MustCompile(`(?i)(?:jdbc:|mongodb\+srv://|postgres://|mysql://|redis://)\S+`),
			"ip_address":  regexp.MustCompile(`\b(?:\d{1,3}\.){3}\d{1,3}\b`),
			"aws_key":     regexp.MustCompile(`(?:AKIA|ABIA|ACCA|ASIA)[0-9A-Z]{16}`),
			"private_key": regexp.MustCompile(`-----BEGIN (?:RSA |EC |DSA )?PRIVATE KEY-----`),

			// Employee ID patterns common in Oracle Fusion
			"employee_id": regexp.MustCompile(`\b(?:EMP[-_]?\d{3,8}|E\d{5,8})\b`),

			// Person name values in structured data (JSON field: value patterns)
			"person_name_field": regexp.MustCompile(`(?i)"(?:PersonName|DisplayName|FullName|ManagerName|SupervisorName|WorkerName|ApproverName|FirstName|LastName|MiddleName)"\s*:\s*"([^"]{2,60})"`),

			// Organization name values in structured data (legal entities, business units — not departments)
			"org_name_field": regexp.MustCompile(`(?i)"(?:LegalEntityName|BusinessUnitName|OrganizationName|CompanyName)"\s*:\s*"([^"]{2,80})"`),

			// Base64-encoded Basic auth headers (defense-in-depth: catch leaked credentials)
			"basic_auth": regexp.MustCompile(`(?i)Basic\s+[A-Za-z0-9+/=]{8,}`),

			// Password values in JSON fields
			"password_field": regexp.MustCompile(`(?i)"(?:password|passwd|pwd|secret|credential|fusion_password)"\s*:\s*"([^"]{1,200})"`),
		},
	}
}

// captureGroupPatterns lists patterns where we want to extract the capture
// group (the sensitive value) instead of the full regex match, so that JSON
// structure is preserved when masking.
var captureGroupPatterns = map[string]bool{
	"api_key":           true,
	"person_name_field": true,
	"org_name_field":    true,
	"password_field":    true,
}

// Detect returns all matches found in the input text, keyed by pattern name.
// For patterns with capture groups (JSON field patterns), only the captured
// value is returned so that masking does not corrupt JSON structure.
func (d *PatternDetector) Detect(text string) map[string][]string {
	matches := make(map[string][]string)
	for name, pattern := range d.patterns {
		if captureGroupPatterns[name] {
			submatches := pattern.FindAllStringSubmatch(text, -1)
			var values []string
			for _, sm := range submatches {
				if len(sm) > 1 && sm[1] != "" {
					values = append(values, sm[1])
				}
			}
			if len(values) > 0 {
				matches[name] = values
			}
		} else {
			found := pattern.FindAllString(text, -1)
			if len(found) > 0 {
				matches[name] = found
			}
		}
	}
	return matches
}
