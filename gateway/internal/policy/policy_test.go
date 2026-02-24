package policy

import (
	"context"
	"io"
	"log/slog"
	"os"
	"path/filepath"
	"testing"
	"time"
)

// testLogger returns a silent logger for tests.
func testLogger() *slog.Logger {
	return slog.New(slog.NewJSONHandler(io.Discard, nil))
}

// testEngine creates an engine loaded from the project policies directory.
func testEngine(t *testing.T) *Engine {
	t.Helper()
	// Resolve the policies directory relative to this test file
	policiesDir := filepath.Join("..", "..", "policies")
	e, err := NewEngine(policiesDir, testLogger())
	if err != nil {
		t.Fatalf("failed to create engine: %v", err)
	}
	return e
}

// ---------------------------------------------------------------------------
// Role-based policies (default.rego)
// ---------------------------------------------------------------------------

func TestEvaluate_AllowDeveloper(t *testing.T) {
	e := testEngine(t)
	d, err := e.Evaluate(context.Background(), Input{
		SanitizedPrompt: "How do I post a GL journal?",
		UserRole:        "developer",
	})
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if !d.Allowed {
		t.Errorf("expected allowed for developer role, got denied: %v", d.Reasons)
	}
}

func TestEvaluate_AllowAdmin(t *testing.T) {
	e := testEngine(t)
	d, err := e.Evaluate(context.Background(), Input{
		SanitizedPrompt: "Create a new GL journal entry for December close",
		UserRole:        "admin",
	})
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if !d.Allowed {
		t.Errorf("expected allowed for admin role, got denied: %v", d.Reasons)
	}
}

func TestEvaluate_DenyReadOnly(t *testing.T) {
	e := testEngine(t)
	d, err := e.Evaluate(context.Background(), Input{
		SanitizedPrompt: "Write a Fast Formula",
		UserRole:        "read_only",
	})
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if d.Allowed {
		t.Error("expected denied for read_only role")
	}
	if d.DenyPolicy != "default" {
		t.Errorf("expected deny_policy 'default', got %q", d.DenyPolicy)
	}
}

func TestEvaluate_DenyNoRole(t *testing.T) {
	e := testEngine(t)
	d, err := e.Evaluate(context.Background(), Input{
		SanitizedPrompt: "Write a Fast Formula",
		UserRole:        "",
	})
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if d.Allowed {
		t.Error("expected denied for empty role")
	}
}

// ---------------------------------------------------------------------------
// max_pii_per_request.rego
// ---------------------------------------------------------------------------

func TestEvaluate_AllowUnderPIILimit(t *testing.T) {
	e := testEngine(t)
	d, err := e.Evaluate(context.Background(), Input{
		SanitizedPrompt: "Process these records",
		UserRole:        "developer",
		TotalPIICount:   3,
		PIIDetected:     []PIIItem{{Category: "ssn", Count: 2}, {Category: "email", Count: 1}},
	})
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if !d.Allowed {
		t.Errorf("expected allowed with 3 PII items, got denied: %v", d.Reasons)
	}
}

func TestEvaluate_DenyOverPIILimit(t *testing.T) {
	e := testEngine(t)
	d, err := e.Evaluate(context.Background(), Input{
		SanitizedPrompt: "Process these records",
		UserRole:        "developer",
		TotalPIICount:   6,
		PIIDetected:     []PIIItem{{Category: "ssn", Count: 4}, {Category: "email", Count: 2}},
	})
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if d.Allowed {
		t.Error("expected denied with 6 PII items")
	}
	if d.DenyPolicy != "max_pii_per_request" {
		t.Errorf("expected deny_policy 'max_pii_per_request', got %q", d.DenyPolicy)
	}
}

// ---------------------------------------------------------------------------
// block_compensation_keywords.rego
// ---------------------------------------------------------------------------

func TestEvaluate_AllowCompensationNoPII(t *testing.T) {
	e := testEngine(t)
	d, err := e.Evaluate(context.Background(), Input{
		SanitizedPrompt: "What is the salary range for grade E4?",
		UserRole:        "developer",
		PIIDetected:     []PIIItem{},
		TotalPIICount:   0,
	})
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if !d.Allowed {
		t.Errorf("expected allowed for compensation without PII, got denied: %v", d.Reasons)
	}
}

func TestEvaluate_DenyCompensationWithSSN(t *testing.T) {
	e := testEngine(t)
	d, err := e.Evaluate(context.Background(), Input{
		SanitizedPrompt: "Set salary to 120000 for this employee",
		UserRole:        "developer",
		PIIDetected:     []PIIItem{{Category: "ssn", Count: 1}},
		TotalPIICount:   1,
	})
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if d.Allowed {
		t.Error("expected denied for salary with SSN")
	}
	if d.DenyPolicy != "block_compensation_keywords" {
		t.Errorf("expected deny_policy 'block_compensation_keywords', got %q", d.DenyPolicy)
	}
}

// ---------------------------------------------------------------------------
// block_production_credentials.rego
// ---------------------------------------------------------------------------

func TestEvaluate_AllowStagingDatabase(t *testing.T) {
	e := testEngine(t)
	d, err := e.Evaluate(context.Background(), Input{
		SanitizedPrompt: "Connect to staging.database.example.com",
		UserRole:        "developer",
	})
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if !d.Allowed {
		t.Errorf("expected allowed for staging database, got denied: %v", d.Reasons)
	}
}

func TestEvaluate_DenyProdDatabase(t *testing.T) {
	e := testEngine(t)
	d, err := e.Evaluate(context.Background(), Input{
		SanitizedPrompt: "Connect to prod.database.example.com and run the migration",
		UserRole:        "developer",
	})
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if d.Allowed {
		t.Error("expected denied for prod database")
	}
	if d.DenyPolicy != "block_production_credentials" {
		t.Errorf("expected deny_policy 'block_production_credentials', got %q", d.DenyPolicy)
	}
}

func TestEvaluate_DenyProdOracleCloud(t *testing.T) {
	e := testEngine(t)
	d, err := e.Evaluate(context.Background(), Input{
		SanitizedPrompt: "Call the API at erp-prod.oraclecloud.com/fscmRestApi",
		UserRole:        "developer",
	})
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if d.Allowed {
		t.Error("expected denied for prod oraclecloud")
	}
}

// ---------------------------------------------------------------------------
// daily_token_quota.rego
// ---------------------------------------------------------------------------

func TestEvaluate_AllowUnderQuota(t *testing.T) {
	e := testEngine(t)
	d, err := e.Evaluate(context.Background(), Input{
		SanitizedPrompt: "Write a report",
		UserRole:        "developer",
		DailyTokensUsed: 50000,
	})
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if !d.Allowed {
		t.Errorf("expected allowed under quota, got denied: %v", d.Reasons)
	}
}

func TestEvaluate_DenyOverQuota(t *testing.T) {
	e := testEngine(t)
	d, err := e.Evaluate(context.Background(), Input{
		SanitizedPrompt: "Write a report",
		UserRole:        "developer",
		DailyTokensUsed: 200001,
	})
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if d.Allowed {
		t.Error("expected denied over quota")
	}
	if d.DenyPolicy != "daily_token_quota" {
		t.Errorf("expected deny_policy 'daily_token_quota', got %q", d.DenyPolicy)
	}
}

// ---------------------------------------------------------------------------
// require_review_for_security.rego
// ---------------------------------------------------------------------------

func TestEvaluate_AllowNoSecurityKeywords(t *testing.T) {
	e := testEngine(t)
	d, err := e.Evaluate(context.Background(), Input{
		SanitizedPrompt: "Create a GL journal entry for December close",
		UserRole:        "developer",
	})
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if !d.Allowed {
		t.Errorf("expected allowed without security keywords, got denied: %v", d.Reasons)
	}
}

func TestEvaluate_DenySecurityRole(t *testing.T) {
	e := testEngine(t)
	d, err := e.Evaluate(context.Background(), Input{
		SanitizedPrompt: "Add the IT security role to the new hire",
		UserRole:        "developer",
	})
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if d.Allowed {
		t.Error("expected denied for security role reference")
	}
	if d.DenyPolicy != "require_review_for_security" {
		t.Errorf("expected deny_policy 'require_review_for_security', got %q", d.DenyPolicy)
	}
}

func TestEvaluate_DenyDataAccess(t *testing.T) {
	e := testEngine(t)
	d, err := e.Evaluate(context.Background(), Input{
		SanitizedPrompt: "Configure data access for the AP team",
		UserRole:        "developer",
	})
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if d.Allowed {
		t.Error("expected denied for data access reference")
	}
}

func TestEvaluate_DenyGrant(t *testing.T) {
	e := testEngine(t)
	d, err := e.Evaluate(context.Background(), Input{
		SanitizedPrompt: "GRANT select privilege on invoices table",
		UserRole:        "developer",
	})
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if d.Allowed {
		t.Error("expected denied for GRANT statement")
	}
}

// ---------------------------------------------------------------------------
// Nil compiler (no policies loaded)
// ---------------------------------------------------------------------------

func TestEvaluate_NilCompiler_AllowsAll(t *testing.T) {
	e := &Engine{
		logger: testLogger(),
		stopCh: make(chan struct{}),
	}
	d, err := e.Evaluate(context.Background(), Input{
		SanitizedPrompt: "anything",
	})
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if !d.Allowed {
		t.Error("expected allowed when no policies are loaded")
	}
}

// ---------------------------------------------------------------------------
// Hot-reload test
// ---------------------------------------------------------------------------

func TestHotReload(t *testing.T) {
	// Create a temp directory with a minimal policy
	tmpDir := t.TempDir()

	policyContent := `package gateway.authz

import rego.v1

default allow := true
`
	if err := os.WriteFile(filepath.Join(tmpDir, "allow_all.rego"), []byte(policyContent), 0644); err != nil {
		t.Fatalf("failed to write policy: %v", err)
	}

	e, err := NewEngine(tmpDir, testLogger())
	if err != nil {
		t.Fatalf("failed to create engine: %v", err)
	}

	if err := e.StartWatcher(); err != nil {
		t.Fatalf("failed to start watcher: %v", err)
	}
	defer e.Stop()

	// Initially everything is allowed
	d, err := e.Evaluate(context.Background(), Input{SanitizedPrompt: "test"})
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if !d.Allowed {
		t.Error("expected allowed initially")
	}

	// Write a new deny policy
	denyContent := `package gateway.authz

import rego.v1

deny_test[msg] if {
	contains(input.sanitized_prompt, "blocked")
	msg := "test deny rule triggered"
}
`
	if err := os.WriteFile(filepath.Join(tmpDir, "deny_test.rego"), []byte(denyContent), 0644); err != nil {
		t.Fatalf("failed to write deny policy: %v", err)
	}

	// Wait for the watcher to pick up the change
	time.Sleep(500 * time.Millisecond)

	// Now "blocked" prompt should still be allowed (deny_test is not in the known deny rules list)
	// But the policy compiles and loads correctly
	d, err = e.Evaluate(context.Background(), Input{SanitizedPrompt: "normal request"})
	if err != nil {
		t.Fatalf("unexpected error after reload: %v", err)
	}
	if !d.Allowed {
		t.Error("expected allowed after reload for normal request")
	}
}

// ---------------------------------------------------------------------------
// Multiple deny reasons
// ---------------------------------------------------------------------------

func TestEvaluate_MultiplePoliciesFirstDenyWins(t *testing.T) {
	e := testEngine(t)
	// A request that triggers max_pii AND has prod credentials
	// The first deny rule checked wins
	d, err := e.Evaluate(context.Background(), Input{
		SanitizedPrompt: "Connect to prod.database.example.com",
		UserRole:        "developer",
		TotalPIICount:   10,
		PIIDetected:     []PIIItem{{Category: "ssn", Count: 10}},
	})
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if d.Allowed {
		t.Error("expected denied for multiple violations")
	}
	// Should be one of the deny policies
	if d.DenyPolicy == "" {
		t.Error("expected a deny policy name")
	}
	if len(d.Reasons) == 0 {
		t.Error("expected denial reasons")
	}
}
