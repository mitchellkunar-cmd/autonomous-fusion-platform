package sanitizer

import "regexp"

// OracleDetector detects Oracle Fusion-specific sensitive patterns.
//
// Only patterns that contain identifying or infrastructure data are detected.
// Structural/analytical patterns (FBDI field names, REST API paths, OTBI
// subject areas, BIP report paths) are intentionally excluded so that Claude
// can see the metadata it needs for useful analysis.
type OracleDetector struct {
	patterns map[string]*regexp.Regexp
}

func NewOracleDetector() *OracleDetector {
	return &OracleDetector{
		patterns: map[string]*regexp.Regexp{
			// Oracle Object IDs: 15-17 digit numbers typical in Fusion REST responses
			"oracle_object_id": regexp.MustCompile(`\b[23]\d{14,16}\b`),

			// Fast Formula syntax (contains business logic)
			"fast_formula": regexp.MustCompile(`(?i)\b(?:FORMULA_NAME|DEFAULT\s+FOR|INPUTS\s+ARE|l_\w+|PER_ASG_\w+|PAY_\w+|HR_\w+)\b`),

			// OIC integration endpoints (real infrastructure URLs)
			"oic_endpoint": regexp.MustCompile(`(?i)[a-z0-9\-]+\.integration\.ocp\.oraclecloud\.com`),

			// Person name values in Fusion REST JSON responses
			"fusion_person_name": regexp.MustCompile(`(?i)"(?:PersonName|DisplayName|FullName|ManagerName|SupervisorName|WorkerName|ApproverName)"\s*:\s*"([^"]{2,60})"`),

			// Employee/worker ID values in Fusion REST JSON responses
			"fusion_employee_id": regexp.MustCompile(`(?i)"(?:PersonNumber|EmployeeNumber|WorkerNumber|PersonId)"\s*:\s*"?(\d{3,10}|[A-Z]{1,3}\d{3,8})"?`),

			// Organization name values in Fusion REST JSON responses (not department names)
			"fusion_org_name": regexp.MustCompile(`(?i)"(?:LegalEntityName|BusinessUnitName|OrganizationName)"\s*:\s*"([^"]{2,80})"`),

			// --- ANALYTICAL PATTERNS INTENTIONALLY EXCLUDED ---
			// The following are NOT masked because Claude needs them for useful analysis:
			// - fbdi_field (LedgerId, AccountingDate, etc.) — structural column names
			// - fusion_rest_api (/fscmRestApi/resources/...) — API path metadata
			// - otbi_subject_area (oracle.apps.fscm...) — report subject areas
			// - bip_report (/xmlpserver/...) — report path metadata
		},
	}
}

// oracleCaptureGroupPatterns lists Oracle patterns where only the capture group
// (the sensitive value) should be extracted to avoid corrupting JSON structure.
var oracleCaptureGroupPatterns = map[string]bool{
	"fusion_person_name": true,
	"fusion_employee_id": true,
	"fusion_org_name":    true,
}

// Detect returns all Oracle-specific matches found in the input text.
// For patterns with capture groups, only the captured value is returned.
func (d *OracleDetector) Detect(text string) map[string][]string {
	matches := make(map[string][]string)
	for name, pattern := range d.patterns {
		if oracleCaptureGroupPatterns[name] {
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
