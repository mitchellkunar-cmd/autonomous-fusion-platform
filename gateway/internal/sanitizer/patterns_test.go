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

func TestPatternDetector_EmployeeID(t *testing.T) {
	d := NewPatternDetector()
	matches := d.Detect("Employee EMP001 and worker E12345 assigned to project")
	if ids, ok := matches["employee_id"]; !ok || len(ids) != 2 {
		t.Errorf("expected 2 employee ID matches, got %v", matches["employee_id"])
	}
}

func TestPatternDetector_PersonNameField(t *testing.T) {
	d := NewPatternDetector()
	matches := d.Detect(`{"FirstName": "John", "LastName": "Smith", "ManagerName": "Jane Doe"}`)
	if names, ok := matches["person_name_field"]; !ok || len(names) < 3 {
		t.Errorf("expected at least 3 person name field matches, got %v", matches["person_name_field"])
	}
}

func TestPatternDetector_OrgNameField(t *testing.T) {
	d := NewPatternDetector()
	matches := d.Detect(`{"LegalEntityName": "Acme Corporation", "CompanyName": "Globex Inc"}`)
	if orgs, ok := matches["org_name_field"]; !ok || len(orgs) != 2 {
		t.Errorf("expected 2 org name field matches, got %v", matches["org_name_field"])
	}
}

func TestPatternDetector_DepartmentName_NoMatch(t *testing.T) {
	d := NewPatternDetector()
	matches := d.Detect(`{"DepartmentName": "Finance", "TeamName": "Backend"}`)
	if _, ok := matches["org_name_field"]; ok {
		t.Errorf("DepartmentName and TeamName should NOT match org_name_field, got %v", matches["org_name_field"])
	}
}

func TestPatternDetector_BasicAuth(t *testing.T) {
	d := NewPatternDetector()
	matches := d.Detect(`Authorization: Basic YWRtaW46c2VjcmV0`)
	if auths, ok := matches["basic_auth"]; !ok || len(auths) != 1 {
		t.Errorf("expected 1 basic auth match, got %v", matches["basic_auth"])
	}
}

func TestPatternDetector_PasswordField(t *testing.T) {
	d := NewPatternDetector()
	matches := d.Detect(`{"fusion_password": "MyS3cretP@ss!", "other": "data"}`)
	if pws, ok := matches["password_field"]; !ok || len(pws) != 1 {
		t.Errorf("expected 1 password field match, got %v", matches["password_field"])
	}
}

func TestPatternDetector_PasswordField_MultipleVariants(t *testing.T) {
	d := NewPatternDetector()
	matches := d.Detect(`{"password": "abc123", "secret": "xyz789"}`)
	if pws, ok := matches["password_field"]; !ok || len(pws) != 2 {
		t.Errorf("expected 2 password field matches, got %v", matches["password_field"])
	}
}
