package sanitizer

import "regexp"

// OracleDetector detects Oracle Fusion-specific sensitive patterns.
type OracleDetector struct {
	patterns map[string]*regexp.Regexp
}

func NewOracleDetector() *OracleDetector {
	return &OracleDetector{
		patterns: map[string]*regexp.Regexp{
			// Oracle Object IDs: 15-17 digit numbers typical in Fusion REST responses
			"oracle_object_id": regexp.MustCompile(`\b[23]\d{14,16}\b`),

			// Fast Formula syntax
			"fast_formula": regexp.MustCompile(`(?i)\b(?:FORMULA_NAME|DEFAULT\s+FOR|INPUTS\s+ARE|l_\w+|PER_ASG_\w+|PAY_\w+|HR_\w+)\b`),

			// FBDI field references (common template column headers)
			"fbdi_field": regexp.MustCompile(`(?i)\b(?:LedgerId|AccountingDate|JournalSourceName|JournalCategoryName|CurrencyCode|ActualFlag|SegmentValue\d*|DebitAmount|CreditAmount|BatchName|BatchDescription)\b`),

			// OIC integration endpoints
			"oic_endpoint": regexp.MustCompile(`(?i)[a-z0-9\-]+\.integration\.ocp\.oraclecloud\.com`),

			// Fusion REST API paths
			"fusion_rest_api": regexp.MustCompile(`(?i)/(?:fscm|hcm|crmRest|prc)RestApi/resources/\S+`),

			// OTBI subject areas
			"otbi_subject_area": regexp.MustCompile(`(?i)oracle\.apps\.(?:fscm|hcm|scm|prc)\.\S+`),

			// BIP report paths and data model references
			"bip_report": regexp.MustCompile(`(?i)(?:/xmlpserver/|/xdo/|Custom/\w+/\w+\.xdo)`),
		},
	}
}

// Detect returns all Oracle-specific matches found in the input text.
func (d *OracleDetector) Detect(text string) map[string][]string {
	matches := make(map[string][]string)
	for name, pattern := range d.patterns {
		found := pattern.FindAllString(text, -1)
		if len(found) > 0 {
			matches[name] = found
		}
	}
	return matches
}
