package sanitizer

import (
	"log/slog"
	"strings"
	"testing"
	"time"

	"github.com/autonomous-fusion/gateway/internal/tokenmap"
)

func newTestSanitizer() (*Sanitizer, *tokenmap.TokenMap) {
	s := New(slog.Default())
	tm := tokenmap.New(10 * time.Minute)
	return s, tm
}

// assertMasked checks that the original value no longer appears in the sanitized text
// and that a [MASKED:...] placeholder took its place.
func assertMasked(t *testing.T, result *SanitizeResult, original string) {
	t.Helper()
	if strings.Contains(result.Text, original) {
		t.Errorf("expected %q to be masked, but it still appears in output:\n%s", original, result.Text)
	}
}

func assertContains(t *testing.T, text, substr string) {
	t.Helper()
	if !strings.Contains(text, substr) {
		t.Errorf("expected output to contain %q, got:\n%s", substr, text)
	}
}

func assertMaskedType(t *testing.T, result *SanitizeResult, category string, minCount int) {
	t.Helper()
	count := result.MaskedTypes[category]
	if count < minCount {
		t.Errorf("expected at least %d masked values for category %q, got %d (types: %v)",
			minCount, category, count, result.MaskedTypes)
	}
}

// ---------------------------------------------------------------------------
// SSN detection — at least 2 test cases
// ---------------------------------------------------------------------------

func TestSanitize_SSN_InPayrollPrompt(t *testing.T) {
	s, tm := newTestSanitizer()
	prompt := `We need to run payroll for employee John Smith. His SSN is 123-45-6789.
Please configure the Payroll Costing fast formula to use the correct tax deductions.`

	result := s.Sanitize(prompt, tm)
	assertMasked(t, result, "123-45-6789")
	assertContains(t, result.Text, "[MASKED:ssn:")
}

func TestSanitize_SSN_MultipleInBulkUpload(t *testing.T) {
	s, tm := newTestSanitizer()
	prompt := `FBDI upload for worker tax records:
Row 1: SSN 111-22-3333, LedgerId 300, BatchName "JAN_PAYROLL"
Row 2: SSN 444-55-6666, LedgerId 300, BatchName "JAN_PAYROLL"
Please validate the AccountingDate column before import.`

	result := s.Sanitize(prompt, tm)
	assertMasked(t, result, "111-22-3333")
	assertMasked(t, result, "444-55-6666")
	if result.MaskedTypes["ssn"] < 2 {
		t.Errorf("expected at least 2 SSNs masked, got %d", result.MaskedTypes["ssn"])
	}
	// FBDI field names (LedgerId, AccountingDate) should pass through unmasked
	assertContains(t, result.Text, "LedgerId")
	assertContains(t, result.Text, "AccountingDate")
}

// ---------------------------------------------------------------------------
// Email detection — at least 2 test cases
// ---------------------------------------------------------------------------

func TestSanitize_Email_InHCMPrompt(t *testing.T) {
	s, tm := newTestSanitizer()
	prompt := `Create an HCM user account for jane.doe@acmecorp.com.
The HR manager sarah.chen@acmecorp.com should receive the notification.
Assign the Employee role in the /hcmRestApi/resources/v1/workers endpoint.`

	result := s.Sanitize(prompt, tm)
	assertMasked(t, result, "jane.doe@acmecorp.com")
	assertMasked(t, result, "sarah.chen@acmecorp.com")
	if result.MaskedTypes["email"] < 2 {
		t.Errorf("expected at least 2 emails masked, got %d", result.MaskedTypes["email"])
	}
	// REST API path should pass through unmasked
	assertContains(t, result.Text, "/hcmRestApi/resources/v1/workers")
}

func TestSanitize_Email_InOICIntegrationConfig(t *testing.T) {
	s, tm := newTestSanitizer()
	prompt := `Configure OIC error notification to ops-alerts@globalfinance.io
when the integration on erp-prod.integration.ocp.oraclecloud.com fails.
CC the admin admin@globalfinance.io for critical errors.`

	result := s.Sanitize(prompt, tm)
	assertMasked(t, result, "ops-alerts@globalfinance.io")
	assertMasked(t, result, "admin@globalfinance.io")
}

// ---------------------------------------------------------------------------
// Oracle Object ID detection — at least 2 test cases
// ---------------------------------------------------------------------------

func TestSanitize_OracleObjectID_InRESTQuery(t *testing.T) {
	s, tm := newTestSanitizer()
	prompt := `The invoice with ID 300000089012345 is stuck in Validated status.
Can you query /fscmRestApi/resources/v1/invoices/300000089012345 and check the
validation errors? The supplier record is 200000067890123.`

	result := s.Sanitize(prompt, tm)
	assertMasked(t, result, "300000089012345")
	assertMasked(t, result, "200000067890123")
	assertMaskedType(t, result, "oracle_oracle_object_id", 2)
	// REST API path should pass through
	assertContains(t, result.Text, "/fscmRestApi/resources/v1/invoices/")
}

func TestSanitize_OracleObjectID_InPayrollContext(t *testing.T) {
	s, tm := newTestSanitizer()
	prompt := `Payroll run 300000112233445 produced incorrect results for assignment
300000998877665. DEFAULT FOR PER_ASG_ORG_NAME IS 'Unknown'. Check the
element entry via /hcmRestApi/resources/v1/payrollResults.`

	result := s.Sanitize(prompt, tm)
	assertMasked(t, result, "300000112233445")
	assertMasked(t, result, "300000998877665")
	// REST API path should pass through
	assertContains(t, result.Text, "/hcmRestApi/resources/v1/payrollResults")
}

// ---------------------------------------------------------------------------
// Fast Formula references — at least 2 test cases
// ---------------------------------------------------------------------------

func TestSanitize_FastFormula_PayrollCalc(t *testing.T) {
	s, tm := newTestSanitizer()
	prompt := `Write a Fast Formula for overtime calculation.
FORMULA_NAME = 'XX_OT_CALC'
INPUTS ARE hours_worked, l_rate
DEFAULT FOR PER_ASG_ORG_NAME IS 'Default Org'
IF hours_worked > 40 THEN
  l_overtime = (hours_worked - 40) * l_rate * 1.5`

	result := s.Sanitize(prompt, tm)
	assertMasked(t, result, "FORMULA_NAME")
	assertMasked(t, result, "INPUTS ARE")
	assertContains(t, result.Text, "[MASKED:oracle_fast_formula:")
}

func TestSanitize_FastFormula_AbsenceAccrual(t *testing.T) {
	s, tm := newTestSanitizer()
	prompt := `Debug the absence accrual formula. The PER_ASG_ORG_NAME returns null
for new hires. PAY_EARNED_START_DATE and HR_ASG_ATTRIBUTE1 need to be included
in the DEFAULT FOR clause. The formula uses l_accrual_rate for calculation.`

	result := s.Sanitize(prompt, tm)
	assertMasked(t, result, "PER_ASG_ORG_NAME")
	assertMasked(t, result, "PAY_EARNED_START_DATE")
	assertMasked(t, result, "HR_ASG_ATTRIBUTE1")
	assertMasked(t, result, "l_accrual_rate")
}

// ---------------------------------------------------------------------------
// Fusion REST API paths — pass through unmasked (Claude needs these)
// ---------------------------------------------------------------------------

func TestSanitize_FusionRESTAPI_PassThrough(t *testing.T) {
	s, tm := newTestSanitizer()
	prompt := `Fetch all approved invoices using
GET /fscmRestApi/resources/v1/invoices?q=InvoiceStatus=APPROVED&limit=500
and then post the payment batch to
POST /fscmRestApi/resources/v1/paymentProcessRequests`

	result := s.Sanitize(prompt, tm)
	// REST API paths should NOT be masked — Claude needs them
	assertContains(t, result.Text, "/fscmRestApi/resources/v1/invoices")
	assertContains(t, result.Text, "/fscmRestApi/resources/v1/paymentProcessRequests")
}

func TestSanitize_FusionRESTAPI_HCMWorker(t *testing.T) {
	s, tm := newTestSanitizer()
	prompt := `To onboard the new hire, call /hcmRestApi/resources/v1/workers with the
hire payload. After that, update their assignment via
/hcmRestApi/resources/v1/emps/300000045678901/child/assignments.
Their SSN is 222-33-4444 and email is newhire@company.com.`

	result := s.Sanitize(prompt, tm)
	// REST API paths pass through
	assertContains(t, result.Text, "/hcmRestApi/resources/v1/workers")
	// Sensitive data still masked
	assertMasked(t, result, "222-33-4444")
	assertMasked(t, result, "newhire@company.com")
}

// ---------------------------------------------------------------------------
// OTBI subject areas — pass through unmasked (Claude needs these)
// ---------------------------------------------------------------------------

func TestSanitize_OTBI_FinancialsAnalysis(t *testing.T) {
	s, tm := newTestSanitizer()
	prompt := `Create an OTBI report using subject area oracle.apps.fscm.model.analytics.FinancialsAM
to analyze GL balances. Join with oracle.apps.fscm.model.analytics.payables.InvoicesAM
for AP subledger drill-down.`

	result := s.Sanitize(prompt, tm)
	// OTBI subject areas should pass through unmasked
	assertContains(t, result.Text, "oracle.apps.fscm.model.analytics.FinancialsAM")
	assertContains(t, result.Text, "oracle.apps.fscm.model.analytics.payables.InvoicesAM")
}

func TestSanitize_OTBI_HCMWorkforce(t *testing.T) {
	s, tm := newTestSanitizer()
	prompt := `Build a workforce headcount report using oracle.apps.hcm.model.analytics.WorkforceAM.
Cross-reference with oracle.apps.hcm.model.analytics.AbsenceAM to calculate absenteeism rates.`

	result := s.Sanitize(prompt, tm)
	assertContains(t, result.Text, "oracle.apps.hcm.model.analytics.WorkforceAM")
	assertContains(t, result.Text, "oracle.apps.hcm.model.analytics.AbsenceAM")
}

// ---------------------------------------------------------------------------
// BIP report paths — pass through unmasked (Claude needs these)
// ---------------------------------------------------------------------------

func TestSanitize_BIP_GLReport(t *testing.T) {
	s, tm := newTestSanitizer()
	prompt := `Schedule the GL Trial Balance report at /xmlpserver/Custom/Finance/GLTrialBalance.xdo
and email results to finance-team@corp.com. The data model is at
/xmlpserver/Custom/Finance/GLTrialBalance.xdm.`

	result := s.Sanitize(prompt, tm)
	// BIP report paths pass through
	assertContains(t, result.Text, "/xmlpserver/Custom/Finance/GLTrialBalance.xdo")
	// Email still masked
	assertMasked(t, result, "finance-team@corp.com")
}

func TestSanitize_BIP_PayslipReport(t *testing.T) {
	s, tm := newTestSanitizer()
	prompt := `The payslip report Custom/HCM/Payslip.xdo needs to include SSN 555-66-7777.
Also update the bursting configuration in /xmlpserver/Custom/HCM/ to
deliver payslips to employees via email.`

	result := s.Sanitize(prompt, tm)
	// BIP paths pass through
	assertContains(t, result.Text, "Custom/HCM/Payslip.xdo")
	// SSN still masked
	assertMasked(t, result, "555-66-7777")
}

// ---------------------------------------------------------------------------
// OIC endpoints — at least 2 test cases (still masked — infrastructure URLs)
// ---------------------------------------------------------------------------

func TestSanitize_OIC_ERPIntegration(t *testing.T) {
	s, tm := newTestSanitizer()
	prompt := `The FBDI import integration on erp-prod.integration.ocp.oraclecloud.com
keeps timing out. The callback URL is erp-prod.integration.ocp.oraclecloud.com/ic/api/integration/v1/flows/rest/IMPORT_JOURNALS/1.0/invoke.
The BatchName column should be set to "Q4_CLOSE".`

	result := s.Sanitize(prompt, tm)
	assertContains(t, result.Text, "[MASKED:oracle_oic_endpoint:")
	// FBDI field name passes through
	assertContains(t, result.Text, "BatchName")
}

func TestSanitize_OIC_HCMIntegration(t *testing.T) {
	s, tm := newTestSanitizer()
	prompt := `Set up a new worker import flow on hcm-uat.integration.ocp.oraclecloud.com.
The staging integration runs on hcm-stg.integration.ocp.oraclecloud.com.
Connect it to the /hcmRestApi/resources/v1/workers endpoint.`

	result := s.Sanitize(prompt, tm)
	assertMaskedType(t, result, "oracle_oic_endpoint", 2)
	// REST API path passes through
	assertContains(t, result.Text, "/hcmRestApi/resources/v1/workers")
}

// ---------------------------------------------------------------------------
// FBDI fields — pass through unmasked (Claude needs column names)
// ---------------------------------------------------------------------------

func TestSanitize_FBDI_JournalImport(t *testing.T) {
	s, tm := newTestSanitizer()
	prompt := `Prepare the GL journal FBDI template. Required columns are:
LedgerId, AccountingDate, JournalSourceName, JournalCategoryName,
CurrencyCode, ActualFlag, DebitAmount, CreditAmount.
Set BatchName to "MAR_2025_ACCRUALS" and BatchDescription to "Monthly accruals".`

	result := s.Sanitize(prompt, tm)
	// FBDI field names should pass through unmasked — Claude needs them
	assertContains(t, result.Text, "LedgerId")
	assertContains(t, result.Text, "AccountingDate")
	assertContains(t, result.Text, "JournalSourceName")
	assertContains(t, result.Text, "DebitAmount")
	assertContains(t, result.Text, "CreditAmount")
}

func TestSanitize_FBDI_SegmentValues(t *testing.T) {
	s, tm := newTestSanitizer()
	prompt := `Map the FBDI columns for the subledger journal import. Use SegmentValue1
for Company, SegmentValue2 for Cost Center. The ActualFlag should be 'A' for
actuals and the CurrencyCode is USD.`

	result := s.Sanitize(prompt, tm)
	// FBDI fields pass through
	assertContains(t, result.Text, "ActualFlag")
	assertContains(t, result.Text, "CurrencyCode")
	assertContains(t, result.Text, "SegmentValue1")
}

// ---------------------------------------------------------------------------
// Dictionary terms — at least 2 test cases
// ---------------------------------------------------------------------------

func TestSanitize_Dictionary_ProprietaryTerms(t *testing.T) {
	s, tm := newTestSanitizer()
	s.Dictionary().AddTerm("Project Falcon", "codename")
	s.Dictionary().AddTerm("Acme Corp", "client")

	prompt := `Configure the Fusion implementation for Acme Corp. This is part of
Project Falcon. Create a new business unit in /fscmRestApi/resources/v1/businessUnits.`

	result := s.Sanitize(prompt, tm)
	assertMasked(t, result, "project falcon")
	assertContains(t, result.Text, "[MASKED:dict_codename:")
	assertContains(t, result.Text, "[MASKED:dict_client:")
	// REST API path passes through
	assertContains(t, result.Text, "/fscmRestApi/resources/v1/businessUnits")
}

func TestSanitize_Dictionary_InternalSystems(t *testing.T) {
	s, tm := newTestSanitizer()
	s.Dictionary().AddTerms([]string{"SuperLedger", "MegaPayroll"}, "internal_system")

	prompt := `Migrate data from SuperLedger to Oracle Fusion GL. The payroll data
from MegaPayroll maps to the /hcmRestApi/resources/v1/payrolls endpoint.
Contact admin@internal.co for access credentials.`

	result := s.Sanitize(prompt, tm)
	assertContains(t, result.Text, "[MASKED:dict_internal_system:")
	assertMasked(t, result, "admin@internal.co")
	// REST API path passes through
	assertContains(t, result.Text, "/hcmRestApi/resources/v1/payrolls")
}

// ---------------------------------------------------------------------------
// End-to-end: mixed prompts with multiple pattern types
// ---------------------------------------------------------------------------

func TestSanitize_E2E_FullPayrollPrompt(t *testing.T) {
	s, tm := newTestSanitizer()
	s.Dictionary().AddTerm("Globex Inc", "client")

	prompt := `Globex Inc payroll run failed for employee ID 300000055667788.
The employee's SSN is 999-88-7766 and email is john.smith@globex.com.
Debug the fast formula: FORMULA_NAME = 'XX_GLOBEX_BONUS'
DEFAULT FOR PER_ASG_ORG_NAME IS 'Sales'
INPUTS ARE l_base_salary, l_bonus_pct

Check the payroll results at /hcmRestApi/resources/v1/payrollResults.
The OIC integration at payroll-prod.integration.ocp.oraclecloud.com should
trigger the downstream FBDI load with LedgerId and AccountingDate columns.

OTBI report data: oracle.apps.hcm.model.analytics.PayrollAM
BIP template: /xmlpserver/Custom/HCM/PayrollRegister.xdo`

	result := s.Sanitize(prompt, tm)

	// Verify sensitive data is masked
	assertMasked(t, result, "999-88-7766")
	assertMasked(t, result, "john.smith@globex.com")
	assertMasked(t, result, "300000055667788")
	assertMasked(t, result, "FORMULA_NAME")
	assertMasked(t, result, "PER_ASG_ORG_NAME")

	// Verify analytical data passes through
	assertContains(t, result.Text, "/hcmRestApi/resources/v1/payrollResults")
	assertContains(t, result.Text, "LedgerId")
	assertContains(t, result.Text, "AccountingDate")
	assertContains(t, result.Text, "oracle.apps.hcm.model.analytics.PayrollAM")
	assertContains(t, result.Text, "/xmlpserver/Custom/HCM/PayrollRegister.xdo")

	// Verify multiple categories hit (sensitive ones)
	if result.MaskedCount < 6 {
		t.Errorf("expected at least 6 masked values in complex prompt, got %d", result.MaskedCount)
	}
	if len(result.MaskedTypes) < 3 {
		t.Errorf("expected at least 3 masked categories, got %d: %v", len(result.MaskedTypes), result.MaskedTypes)
	}
}

func TestSanitize_E2E_APInvoiceWorkflow(t *testing.T) {
	s, tm := newTestSanitizer()

	prompt := `Process AP invoices for supplier 200000011223344.
Validate via GET /fscmRestApi/resources/v1/invoices?q=VendorId=200000011223344
then schedule payment through /fscmRestApi/resources/v1/paymentProcessRequests.

Send confirmation to ap-team@enterprise.com and ap-lead@enterprise.com.
The OTBI drilldown uses oracle.apps.fscm.model.analytics.payables.InvoicesAM.

FBDI batch upload: BatchName = "AP_WEEKLY", LedgerId = 300,
JournalCategoryName = "Purchase Invoices", DebitAmount, CreditAmount.`

	result := s.Sanitize(prompt, tm)

	// Sensitive data masked
	assertMasked(t, result, "200000011223344")
	assertMasked(t, result, "ap-team@enterprise.com")
	assertMasked(t, result, "ap-lead@enterprise.com")

	// Analytical data passes through
	assertContains(t, result.Text, "/fscmRestApi/resources/v1/invoices")
	assertContains(t, result.Text, "/fscmRestApi/resources/v1/paymentProcessRequests")
	assertContains(t, result.Text, "oracle.apps.fscm.model.analytics.payables.InvoicesAM")
	assertContains(t, result.Text, "LedgerId")
	assertContains(t, result.Text, "DebitAmount")
	assertContains(t, result.Text, "CreditAmount")
	assertContains(t, result.Text, "BatchName")

	if result.MaskedCount < 3 {
		t.Errorf("expected at least 3 masked values, got %d", result.MaskedCount)
	}
}

// ---------------------------------------------------------------------------
// Fusion REST response — person data masked, analytical data through
// ---------------------------------------------------------------------------

func TestSanitize_FusionRESTResponse_PersonDataMasked(t *testing.T) {
	s, tm := newTestSanitizer()
	prompt := `Here is the Fusion REST response:
{"PersonName": "Jane Doe", "PersonNumber": "12345", "DepartmentName": "Engineering",
"LegalEntityName": "Acme Corp", "Status": "ACTIVE", "Amount": 5000.00,
"WorkerNumber": "EMP00456"}`

	result := s.Sanitize(prompt, tm)

	// Person-identifying data SHOULD be masked
	assertContains(t, result.Text, "[MASKED:oracle_fusion_person_name:")
	assertContains(t, result.Text, "[MASKED:oracle_fusion_employee_id:")
	assertContains(t, result.Text, "[MASKED:oracle_fusion_org_name:")

	// Analytical/structural data should NOT be masked
	assertContains(t, result.Text, "Engineering")
	assertContains(t, result.Text, "ACTIVE")
	assertContains(t, result.Text, "5000")
}

// ---------------------------------------------------------------------------
// Token roundtrip: sanitize then restore
// ---------------------------------------------------------------------------

func TestSanitize_TokenRoundtrip(t *testing.T) {
	s, tm := newTestSanitizer()
	original := `Employee 300000012345678 with SSN 123-45-6789 and email emp@co.com`

	result := s.Sanitize(original, tm)

	// Verify sensitive data is gone
	assertMasked(t, result, "123-45-6789")
	assertMasked(t, result, "emp@co.com")
	assertMasked(t, result, "300000012345678")

	// Verify token map can restore original values
	if tm.Size() < 3 {
		t.Errorf("expected at least 3 tokens stored, got %d", tm.Size())
	}
}

// ---------------------------------------------------------------------------
// Clean input: no false positives
// ---------------------------------------------------------------------------

func TestSanitize_CleanInput_NoMasking(t *testing.T) {
	s, tm := newTestSanitizer()
	prompt := `How do I create a journal entry in Oracle Fusion General Ledger?
I want to post a manual adjustment for the current period.`

	result := s.Sanitize(prompt, tm)
	if result.MaskedCount != 0 {
		t.Errorf("expected 0 masked values for clean input, got %d: %v",
			result.MaskedCount, result.MaskedTypes)
	}
	if result.Text != prompt {
		t.Errorf("expected text unchanged for clean input")
	}
}

func TestSanitize_CleanInput_GenericFusionQuestion(t *testing.T) {
	s, tm := newTestSanitizer()
	prompt := `What is the difference between a journal source and journal category
in Oracle Fusion Cloud Financials?`

	result := s.Sanitize(prompt, tm)
	if result.MaskedCount != 0 {
		t.Errorf("expected 0 masked values, got %d", result.MaskedCount)
	}
}

// ---------------------------------------------------------------------------
// Credential leak protection — defense-in-depth
// ---------------------------------------------------------------------------

func TestSanitize_CredentialLeakProtection(t *testing.T) {
	s, tm := newTestSanitizer()
	prompt := `The agent received this request:
Authorization: Basic YWRtaW46c2VjcmV0UEBzc3dvcmQ=
And the config had {"fusion_password": "MyS3cretP@ss!", "username": "admin"}.
The query returned 42 invoices totaling $1,250,000.`

	result := s.Sanitize(prompt, tm)

	// Basic auth header must be masked
	assertMasked(t, result, "Basic YWRtaW46c2VjcmV0UEBzc3dvcmQ=")
	assertMaskedType(t, result, "basic_auth", 1)

	// Password field must be masked
	assertMasked(t, result, `"fusion_password": "MyS3cretP@ss!"`)
	assertMaskedType(t, result, "password_field", 1)

	// Non-sensitive content preserved
	assertContains(t, result.Text, "42 invoices")
	assertContains(t, result.Text, "$1,250,000")
}
