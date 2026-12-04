package sanitizer

import (
	"testing"
)

func TestOracleDetector_ObjectID(t *testing.T) {
	d := NewOracleDetector()
	matches := d.Detect("The employee record ID is 300000012345678")
	if ids, ok := matches["oracle_object_id"]; !ok || len(ids) != 1 {
		t.Errorf("expected 1 Oracle object ID match, got %v", matches["oracle_object_id"])
	}
}

func TestOracleDetector_FastFormula(t *testing.T) {
	d := NewOracleDetector()
	matches := d.Detect("FORMULA_NAME = 'MY_FORMULA' and INPUTS ARE salary")
	if ff, ok := matches["fast_formula"]; !ok || len(ff) < 2 {
		t.Errorf("expected at least 2 Fast Formula matches, got %v", matches["fast_formula"])
	}
}

func TestOracleDetector_OICEndpoint(t *testing.T) {
	d := NewOracleDetector()
	matches := d.Detect("Call myinstance.integration.ocp.oraclecloud.com/ic/api/integration/v1/flows")
	if eps, ok := matches["oic_endpoint"]; !ok || len(eps) != 1 {
		t.Errorf("expected 1 OIC endpoint match, got %v", matches["oic_endpoint"])
	}
}

// ---------------------------------------------------------------------------
// Analytical patterns — MUST NOT be masked (Claude needs them)
// ---------------------------------------------------------------------------

func TestOracleDetector_FBDIField_NotMasked(t *testing.T) {
	d := NewOracleDetector()
	matches := d.Detect("Upload LedgerId, AccountingDate, JournalSourceName columns")
	if _, ok := matches["fbdi_field"]; ok {
		t.Errorf("FBDI fields should NOT be masked, but got %v", matches["fbdi_field"])
	}
}

func TestOracleDetector_FusionRESTAPI_NotMasked(t *testing.T) {
	d := NewOracleDetector()
	matches := d.Detect("GET /fscmRestApi/resources/v1/invoices?limit=25")
	if _, ok := matches["fusion_rest_api"]; ok {
		t.Errorf("Fusion REST API paths should NOT be masked, but got %v", matches["fusion_rest_api"])
	}
}

func TestOracleDetector_OTBISubjectArea_NotMasked(t *testing.T) {
	d := NewOracleDetector()
	matches := d.Detect("Subject area: oracle.apps.fscm.model.analytics.FinancialsAM")
	if _, ok := matches["otbi_subject_area"]; ok {
		t.Errorf("OTBI subject areas should NOT be masked, but got %v", matches["otbi_subject_area"])
	}
}

func TestOracleDetector_BIPReport_NotMasked(t *testing.T) {
	d := NewOracleDetector()
	matches := d.Detect("Report at /xmlpserver/Custom/Finance/GLReport.xdo")
	if _, ok := matches["bip_report"]; ok {
		t.Errorf("BIP report paths should NOT be masked, but got %v", matches["bip_report"])
	}
}

// ---------------------------------------------------------------------------
// New person-identifying patterns — MUST be masked
// ---------------------------------------------------------------------------

func TestOracleDetector_FusionPersonName(t *testing.T) {
	d := NewOracleDetector()
	matches := d.Detect(`{"PersonName": "John Smith", "DepartmentName": "Finance"}`)
	if names, ok := matches["fusion_person_name"]; !ok || len(names) != 1 {
		t.Errorf("expected 1 person name match, got %v", matches["fusion_person_name"])
	}
}

func TestOracleDetector_FusionPersonName_Multiple(t *testing.T) {
	d := NewOracleDetector()
	matches := d.Detect(`{"ManagerName": "Jane Doe", "WorkerName": "Bob Jones"}`)
	if names, ok := matches["fusion_person_name"]; !ok || len(names) != 2 {
		t.Errorf("expected 2 person name matches, got %v", matches["fusion_person_name"])
	}
}

func TestOracleDetector_FusionEmployeeId(t *testing.T) {
	d := NewOracleDetector()
	matches := d.Detect(`{"PersonNumber": "12345", "WorkerNumber": "EMP001"}`)
	if ids, ok := matches["fusion_employee_id"]; !ok || len(ids) < 1 {
		t.Errorf("expected at least 1 employee ID match, got %v", matches)
	}
}

func TestOracleDetector_FusionOrgName(t *testing.T) {
	d := NewOracleDetector()
	matches := d.Detect(`{"LegalEntityName": "Acme Corporation", "Status": "ACTIVE"}`)
	if orgs, ok := matches["fusion_org_name"]; !ok || len(orgs) != 1 {
		t.Errorf("expected 1 org name match, got %v", matches)
	}
}

func TestOracleDetector_DepartmentName_NotMasked(t *testing.T) {
	d := NewOracleDetector()
	matches := d.Detect(`{"DepartmentName": "Engineering", "OrganizationName": "Acme Corp"}`)
	// DepartmentName should NOT trigger fusion_org_name (only LegalEntityName, BusinessUnitName, OrganizationName do)
	// OrganizationName SHOULD be masked
	if orgs, ok := matches["fusion_org_name"]; !ok || len(orgs) != 1 {
		t.Errorf("expected exactly 1 org name match (OrganizationName only), got %v", matches["fusion_org_name"])
	}
}
