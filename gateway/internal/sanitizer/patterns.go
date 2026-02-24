package sanitizer

import "regexp"

// PatternDetector detects sensitive data using regex patterns.
type PatternDetector struct {
	patterns map[string]*regexp.Regexp
}

func NewPatternDetector() *PatternDetector {
	return &PatternDetector{
		patterns: map[string]*regexp.Regexp{
			"ssn":           regexp.MustCompile(`\b\d{3}-\d{2}-\d{4}\b`),
			"credit_card":   regexp.MustCompile(`\b(?:\d[ -]*?){13,19}\b`),
			"email":         regexp.MustCompile(`\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b`),
			"phone_us":      regexp.MustCompile(`\b(?:\+1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b`),
			"api_key":       regexp.MustCompile(`(?i)(?:api[_-]?key|apikey|secret[_-]?key)\s*[:=]\s*["']?([A-Za-z0-9\-_]{20,})["']?`),
			"db_conn":       regexp.MustCompile(`(?i)(?:jdbc:|mongodb\+srv://|postgres://|mysql://|redis://)\S+`),
			"ip_address":    regexp.MustCompile(`\b(?:\d{1,3}\.){3}\d{1,3}\b`),
			"aws_key":       regexp.MustCompile(`(?:AKIA|ABIA|ACCA|ASIA)[0-9A-Z]{16}`),
			"private_key":   regexp.MustCompile(`-----BEGIN (?:RSA |EC |DSA )?PRIVATE KEY-----`),
		},
	}
}

// Detect returns all matches found in the input text, keyed by pattern name.
func (d *PatternDetector) Detect(text string) map[string][]string {
	matches := make(map[string][]string)
	for name, pattern := range d.patterns {
		found := pattern.FindAllString(text, -1)
		if len(found) > 0 {
			matches[name] = found
		}
	}
	return matches
}
