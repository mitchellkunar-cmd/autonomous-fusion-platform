package sanitizer

import (
	"testing"
)

func TestPatternDetector_SSN(t *testing.T) {
	d := NewPatternDetector()
	matches := d.Detect("My SSN is 123-45-6789 and another is 987-65-4321")
	if ssns, ok := matches["ssn"]; !ok || len(ssns) != 2 {
		t.Errorf("expected 2 SSN matches, got %v", matches["ssn"])
	}
}

func TestPatternDetector_Email(t *testing.T) {
	d := NewPatternDetector()
	matches := d.Detect("Contact john.doe@example.com for details")
	if emails, ok := matches["email"]; !ok || len(emails) != 1 {
		t.Errorf("expected 1 email match, got %v", matches["email"])
	}
}

func TestPatternDetector_APIKey(t *testing.T) {
	d := NewPatternDetector()
	matches := d.Detect(`api_key: "sk-ant-abcdefghijklmnopqrstuvwxyz"`)
	if keys, ok := matches["api_key"]; !ok || len(keys) != 1 {
		t.Errorf("expected 1 API key match, got %v", matches["api_key"])
	}
}

func TestPatternDetector_DBConnection(t *testing.T) {
	d := NewPatternDetector()
	matches := d.Detect("Connect to postgres://user:pass@host:5432/db")
	if conns, ok := matches["db_conn"]; !ok || len(conns) != 1 {
		t.Errorf("expected 1 DB connection match, got %v", matches["db_conn"])
	}
}

func TestPatternDetector_NoMatches(t *testing.T) {
	d := NewPatternDetector()
	matches := d.Detect("This is a clean string with no sensitive data")
	if len(matches) != 0 {
		t.Errorf("expected no matches, got %v", matches)
	}
}
