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

func TestOracleDetector_FBDIField(t *testing.T) {
	d := NewOracleDetector()
	matches := d.Detect("Upload LedgerId, AccountingDate, JournalSourceName columns")
	if fields, ok := matches["fbdi_field"]; !ok || len(fields) != 3 {
		t.Errorf("expected 3 FBDI field matches, got %v", matches["fbdi_field"])
	}
}

func TestOracleDetector_OICEndpoint(t *testing.T) {
	d := NewOracleDetector()
	matches := d.Detect("Call myinstance.integration.ocp.oraclecloud.com/ic/api/integration/v1/flows")
	if eps, ok := matches["oic_endpoint"]; !ok || len(eps) != 1 {
		t.Errorf("expected 1 OIC endpoint match, got %v", matches["oic_endpoint"])
	}
}

func TestOracleDetector_FusionRESTAPI(t *testing.T) {
	d := NewOracleDetector()
	matches := d.Detect("GET /fscmRestApi/resources/v1/invoices?limit=25")
	if paths, ok := matches["fusion_rest_api"]; !ok || len(paths) != 1 {
		t.Errorf("expected 1 Fusion REST API match, got %v", matches["fusion_rest_api"])
	}
}

func TestOracleDetector_OTBISubjectArea(t *testing.T) {
	d := NewOracleDetector()
	matches := d.Detect("Subject area: oracle.apps.fscm.model.analytics.FinancialsAM")
	if areas, ok := matches["otbi_subject_area"]; !ok || len(areas) != 1 {
		t.Errorf("expected 1 OTBI subject area match, got %v", matches["otbi_subject_area"])
	}
}

func TestOracleDetector_BIPReport(t *testing.T) {
	d := NewOracleDetector()
	matches := d.Detect("Report at /xmlpserver/Custom/Finance/GLReport.xdo")
	if reports, ok := matches["bip_report"]; !ok || len(reports) < 1 {
		t.Errorf("expected at least 1 BIP report match, got %v", matches["bip_report"])
	}
}
